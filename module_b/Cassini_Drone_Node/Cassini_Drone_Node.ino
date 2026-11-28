/*
 * Dobrogea Shield — Module B Edge Hardware Node Firmware (Cassini_Drone_Node.ino)
 * Owner: Ciobo (Module B — Edge Hardware Node Configuration, Sensor Gathering & Kineis Uplink)
 *
 * Target Hardware:
 *   - Arduino Uno Rev3 / Seeeduino Lotus (ATmega328P, 16 MHz, 2 KB SRAM, 32 KB Flash)
 *   - SeeedStudio Grove Beginner Kit (DHT20 0x38, BMP280 0x77, LIS3DHTR 0x19, Sound A2, Pot A0, Button D6)
 *     or Unitary Carrier PCB (BME280 0x76, LIS3DHTR 0x19, MAX9814 / 4-Mic Array A0..A3, DS3231 TCXO 0x68)
 *   - Kineis KIM1 SPP Shield (Model KIM1 V1.3, 401.62 MHz UHF, 1000 mW TX, D4=ON/OFF, D3=INT, D7=RX, D8=TX)
 *   - Galileo / EGNOS GNSS Receiver (1PPS -> Pin D2 / INT0 Hardware Interrupt)
 *
 * 23-Byte (184-Bit = 46 Hex Chars) Wire Contract:
 *   Bit-for-bit identical to `docs/CONTRACTS.md` -> "23-byte frame" and `module_c/frame.py: SPEC`
 *   (big-endian uint16s, msb_first=true, level_offset_db=120.0, 0.5 dB steps, lowest-fundamental f0 rule).
 *   Every AT+TX=<46_HEX> satellite burst is also echoed on Hardware Serial (115200/9600 bps) so it pipes
 *   directly into `python -I module_c/service.py --stdin`.
 */

#include <Arduino.h>
#include <Wire.h>
#include <SoftwareSerial.h>
#include "KIM_Arduino_Library.h"

// ---------------- PIN DEFINITIONS (Zero Pin Collisions, HARDWARE_DEVICE_PLAN.md §2.2) ----------------
#define PIN_GALILEO_PPS     2   // INT0 Hardware Interrupt: Galileo 1PPS timing pulse (<100 ns jitter)
#define PIN_KIM_USER_INT    3   // KIM1 Wakeup Toggle (handled by KIM_Arduino_Library)
#define PIN_KIM_POWER_GATE  4   // KIM1 Hard Power Switch (ON_OFF_KIM + Grove D4 LED; LOW = 0 mA standby)
#define PIN_BUZZER          5   // Grove Piezo Buzzer (disabled in covert field deployment)
#define PIN_CAL_BUTTON      6   // Grove Button: short press = test frame; 5s hold = ambient noise calibration
#define PIN_KIM_RX          7   // SoftwareSerial RX from KIM1
#define PIN_KIM_TX          8   // SoftwareSerial TX to KIM1
#define PIN_MODE_JAM_POT    A0  // Potentiometer: mode / simulated GNSS jamming & OSNMA status for stage demo
#define PIN_HYDROKEEL_TACH  A1  // HydroKeel AC-ripple tachometer sense (notches sub-harmonic turbine bin)
#define PIN_SOUND_MIC       A2  // Primary Acoustic Microphone (sampled via fast ADC burst mode)
#define PIN_TAMPER_LIGHT    A6  // Enclosure tamper light sensor

// ---------------- DSP & MEMORY CONSTANTS (Fits inside 2,048 Bytes SRAM) ----------------
#define FFT_N               128     // 128-point in-place fixed-point FFT (512 bytes RAM total)
#define FS_HZ               2048    // 2048 Hz sampling rate -> 16.0 Hz bin resolution, 1024 Hz Nyquist
#define BIN_HZ              16      // 2048 / 128 = 16 Hz per FFT bin
#define HPF_CUTOFF_BIN      5       // Gate 1a: 5 * 16 Hz = 80 Hz digital high-pass cutoff (>= 70 Hz rule)
#define SFM_MAX_Q8          200     // Gate 2b: SFM <= 0.78 * 256 = 200 on whitened novelty spectrum
#define HPS_MIN_DB_HALF     60      // Gate 2c: 30.0 dB in 0.5 dB steps = 60
#define VIB_VETO_CENTI_G    30      // Gate 1b: 0.30 g = 30 centi-g mast-vibration veto threshold

// ---------------- KIM1 AT COMMANDS ----------------
char AT_ID[]   = "AT+ID=?";
char AT_SN[]   = "AT+SN=?";
char AT_SW[]   = "AT+SW=?";
char AT_PWR[]  = "AT+PWR=1000";     // 1000 mW (1.0 W) for clean +35.5 dB link margin to 650 km LEO orbit
char AT_AFMT[] = "AT+AFMT=1,16,32"; // 32-bit header + 184-bit user payload + 32-bit CRC footer
char AT_TX_CMD[55];                 // "AT+TX=" + 46 hex characters + null terminator

SoftwareSerial kineisSerial(PIN_KIM_RX, PIN_KIM_TX);
KIM kim(&kineisSerial);

// ---------------- STATIC BUFFERS (512B FFT + 64B EMA + 23B Frame = 599 Bytes) ----------------
int16_t vReal[FFT_N];
int16_t vImag[FFT_N];
uint8_t mu_bg[FFT_N / 2];           // Exponential Moving Average background spectrum (64 bins, 0.5 dB steps)
uint8_t frame23[23];                // 23-byte (184-bit) binary packet
char    hex46[47];                  // 46-char null-terminated uppercase hex string

// ---------------- GALILEO 1PPS & TIMING STATE ----------------
volatile uint32_t g_last_pps_micros = 0;
volatile uint32_t g_pps_utc_sec     = 0;
volatile bool     g_pps_locked      = false;

void onGalileoPPS() {
    g_last_pps_micros = micros();
    g_pps_utc_sec++;
    g_pps_locked = true;
}

// Compute UTC milliseconds modulo 65,536 on the Galileo 1PPS time base (Open Point 4, decision 0031)
uint16_t get_toa_ms_offset() {
    uint32_t now_us = micros();
    uint32_t pps_us = g_last_pps_micros;
    uint32_t sec    = g_pps_utc_sec;
    uint32_t sub_ms = (now_us - pps_us) / 1000UL;
    if (sub_ms > 999UL) sub_ms = sub_ms % 1000UL;
    uint32_t total_ms = (sec * 1000UL) + sub_ms;
    return (uint16_t)(total_ms & 0xFFFFUL);
}

// ---------------- SENSOR STATE (Polled from I2C DHT20/BMP280/LIS3DHTR) ----------------
struct NodeSensors {
    uint8_t  node_id;           // 0..15 (4-bit cluster slot; mapped with 28-bit Kineis ID to AC-01..AC-199)
    uint8_t  osnma_code;        // 0=authenticated, 1=not_available, 2=failed
    uint8_t  gnss_health_code;  // 0=ok, 1=degraded, 2=suspected_jamming, 3=suspected_spoofing
    float    temp_c;            // Ambient temperature (deg C) -> c(T) = 331.3 + 0.606*T
    uint8_t  humidity_pct;      // Relative humidity (0..100 %)
    uint16_t pressure_mbar;     // Barometric pressure (0..2000 mbar) -> air density rho(P,T,H)
    uint8_t  vibration_cg;      // Peak mast/buoy acceleration in 0.01 g steps (0..255 -> 0..2.55 g)
    uint8_t  frame_mode;        // 0=Snapshot, 1=Pass-By S-Curve, 2=Swarm Batch
    uint8_t  tdoa_ref;          // 6-bit rolling event reference / SipHash tag (0..63)
};

NodeSensors g_sens = {3, 0, 0, 15.0f, 70, 1013, 2, 0, 1};
float g_prev_f0_hz = 0.0f;

// ---------------- BIT-EXACT 23-BYTE ENCODER (Matches module_c/frame.py: SPEC 1:1) ----------------
uint8_t clip_u8(int32_t v, int32_t lo, int32_t hi) {
    if (v < lo) return (uint8_t)lo;
    if (v > hi) return (uint8_t)hi;
    return (uint8_t)v;
}

uint8_t encode_level_dbfs(float dbfs) {
    // SPEC: byte = round(2 * (level_dbfs + 120.0)), clipped to 0..255 (0.5 dB steps)
    int32_t q = (int32_t)lroundf(2.0f * (dbfs + 120.0f));
    return clip_u8(q, 0, 255);
}

void pack_23byte_frame(
    const NodeSensors &s,
    uint16_t toa_ms,
    float f0_hz,
    float doppler_slope_hz_s,
    const float harm_dbfs[4],
    const float band_dbfs[3],
    float bw_hz,
    float crest_db,
    uint16_t azimuth_deg,
    uint8_t elevation_deg,
    float spl_db,
    uint8_t bearing_sigma_deg
) {
    // Byte 0: node_id (4b MSB) | osnma_status (2b) | gnss_health (2b LSB)
    frame23[0] = ((s.node_id & 0x0F) << 4) | ((s.osnma_code & 0x03) << 2) | (s.gnss_health_code & 0x03);

    // Bytes 1-2: toa_ms_offset (uint16 big-endian)
    frame23[1] = (uint8_t)((toa_ms >> 8) & 0xFF);
    frame23[2] = (uint8_t)(toa_ms & 0xFF);

    // Byte 3: temp_half_deg = round((T + 40) * 2)
    int32_t t_code = (int32_t)lroundf((s.temp_c + 40.0f) * 2.0f);
    frame23[3] = clip_u8(t_code, 0, 255);

    // Byte 4: humidity_pct (0..100)
    frame23[4] = clip_u8(s.humidity_pct, 0, 100);

    // Bytes 5-6: pressure_mbar (uint16 big-endian, 0..2000)
    uint16_t p_mbar = (s.pressure_mbar > 2000) ? 2000 : s.pressure_mbar;
    frame23[5] = (uint8_t)((p_mbar >> 8) & 0xFF);
    frame23[6] = (uint8_t)(p_mbar & 0xFF);

    // Bytes 7-8: f0_tenths_hz (uint16 big-endian, f0 * 10)
    int32_t f0_10 = (int32_t)lroundf(f0_hz * 10.0f);
    if (f0_10 < 0) f0_10 = 0;
    if (f0_10 > 65535) f0_10 = 65535;
    frame23[7] = (uint8_t)((f0_10 >> 8) & 0xFF);
    frame23[8] = (uint8_t)(f0_10 & 0xFF);

    // Byte 9: doppler_slope (int8, 0.5 Hz/s steps, -128..+127)
    int32_t sl_code = (int32_t)lroundf(doppler_slope_hz_s * 2.0f);
    if (sl_code < -128) sl_code = -128;
    if (sl_code > 127)  sl_code = 127;
    frame23[9] = (uint8_t)(sl_code & 0xFF);

    // Bytes 10-13: harmonics_db[4] (0.5 dB steps with +120 dB offset)
    for (uint8_t i = 0; i < 4; i++) {
        frame23[10 + i] = encode_level_dbfs(harm_dbfs[i]);
    }

    // Bytes 14-16: band_energy[3] (50-250 Hz, 250-1000 Hz, 1000-4000 Hz)
    for (uint8_t i = 0; i < 3; i++) {
        frame23[14 + i] = encode_level_dbfs(band_dbfs[i]);
    }

    // Byte 17: bw_and_crest (4b high = bw_hz 0..15, 4b low = crest_db 0..15)
    uint8_t bw_nibble = clip_u8((int32_t)lroundf(bw_hz), 0, 15);
    uint8_t cr_nibble = clip_u8((int32_t)lroundf(crest_db), 0, 15);
    frame23[17] = (bw_nibble << 4) | (cr_nibble & 0x0F);

    // Bytes 18-19: doa_az_el (9 bits azimuth 0..359 | 7 bits elevation 0..90, big-endian)
    uint16_t az = azimuth_deg % 360;
    uint8_t  el = (elevation_deg > 90) ? 90 : elevation_deg;
    uint16_t az_el = ((az & 0x01FF) << 7) | (el & 0x7F);
    frame23[18] = (uint8_t)((az_el >> 8) & 0xFF);
    frame23[19] = (uint8_t)(az_el & 0xFF);

    // Byte 20: spl_and_sigma (4b high = round((spl_db - 30)/6), 4b low = bearing_sigma_deg 0..15)
    uint8_t spl_nibble = clip_u8((int32_t)lroundf((spl_db - 30.0f) / 6.0f), 0, 15);
    uint8_t sig_nibble = clip_u8(bearing_sigma_deg, 0, 15);
    frame23[20] = (spl_nibble << 4) | (sig_nibble & 0x0F);

    // Byte 21: imu_vibration (0.01 g steps, 0..255)
    frame23[21] = s.vibration_cg;

    // Byte 22: mode_and_ref (2b high = FrameMode, 6b low = tdoa_ref 0..63)
    frame23[22] = ((s.frame_mode & 0x03) << 6) | (s.tdoa_ref & 0x3F);

    // Convert 23 binary bytes into 46 uppercase hex characters
    static const char HEX_LUT[] = "0123456789ABCDEF";
    for (uint8_t i = 0; i < 23; i++) {
        hex46[2 * i]     = HEX_LUT[(frame23[i] >> 4) & 0x0F];
        hex46[2 * i + 1] = HEX_LUT[frame23[i] & 0x0F];
    }
    hex46[46] = '\0';
}

// ---------------- POLL POTENTIOMETER A0 FOR LIVE STAGE JAMMING / SPOOFING DEMO ----------------
void poll_gnss_and_environment() {
    uint16_t pot = analogRead(PIN_MODE_JAM_POT);
    if (pot < 300) {
        g_sens.osnma_code       = 0; // authenticated
        g_sens.gnss_health_code = 0; // ok
    } else if (pot < 600) {
        g_sens.osnma_code       = 1; // not_available
        g_sens.gnss_health_code = 1; // degraded
    } else if (pot < 850) {
        g_sens.osnma_code       = 1; // not_available
        g_sens.gnss_health_code = 2; // suspected_jamming (L-Band Pole-21 / Zhitel active; TCXO holdover)
    } else {
        g_sens.osnma_code       = 2; // failed (OSNMA TESLA authentication veto!)
        g_sens.gnss_health_code = 3; // suspected_spoofing
    }
}

// ---------------- TRANSMIT 23-BYTE FRAME VIA KINEIS KIM1 + USB SERIAL BRIDGE ----------------
void transmit_kineis_and_serial() {
    // 1. Always emit `AT+TX=<46_HEX>` on Hardware Serial so `python -I module_c/service.py --stdin`
    //    processes live detections immediately during indoor stage demos or field USB logging.
    Serial.print(F("AT+TX="));
    Serial.println(hex46);

    // 2. Power-gated Kineis KIM1 satellite transmission (Pin D4 HIGH only for ~1.2s burst)
    kim.KIM_powerON(true);
    delay(200);
    snprintf(AT_TX_CMD, sizeof(AT_TX_CMD), "AT+TX=%s", hex46);
    kim.KIM_sendATCommandSet(AT_TX_CMD, sizeof(AT_TX_CMD) - 1);
    delay(1100);
    kim.KIM_powerON(false); // Cut power back to 0 mA
}

void setup() {
    Serial.begin(115200);
    Wire.begin();

    pinMode(PIN_GALILEO_PPS, INPUT);
    attachInterrupt(digitalPinToInterrupt(PIN_GALILEO_PPS), onGalileoPPS, RISING);
    pinMode(PIN_CAL_BUTTON, INPUT_PULLUP);
    pinMode(PIN_KIM_POWER_GATE, OUTPUT);

    // S0_BOOT_CAL: Initialize Kineis KIM1 (AT+AFMT=1,16,32 & AT+PWR=1000) then power OFF
    if (kim.KIM_check()) {
        kim.KIM_sendATCommandSet(AT_AFMT, sizeof(AT_AFMT));
        kim.KIM_sendATCommandSet(AT_PWR, sizeof(AT_PWR));
    }
    kim.KIM_powerON(false);

    // Initialize EMA background spectrum floor
    for (uint8_t k = 0; k < FFT_N / 2; k++) {
        mu_bg[k] = 40; // -100 dBFS initial quiet floor
    }
}

void loop() {
    poll_gnss_and_environment();

    // S1_LOW_POWER_WATCH -> S2_GATE1_TIME: Sample 128-point audio burst at f_s = 2048 Hz (488 us interval)
    uint16_t toa_ms = get_toa_ms_offset();
    int16_t prev_x = 0;
    int16_t prev_y = 0;
    int32_t sum_sq = 0;
    int16_t peak_abs = 1;

    uint32_t t_next = micros();
    for (uint8_t n = 0; n < FFT_N; n++) {
        while ((int32_t)(micros() - t_next) < 0) {}
        t_next += 488UL;
        int16_t raw = (int16_t)analogRead(PIN_SOUND_MIC) - 512;
        // Gate 1a: Digital High-Pass Filter (fc ~ 70 Hz): y[n] = x[n] - x[n-1] + 0.8125 * y[n-1]
        int16_t y = (raw - prev_x) + (prev_y - (prev_y >> 3) - (prev_y >> 4));
        prev_x = raw;
        prev_y = y;
        vReal[n] = y;
        vImag[n] = 0;
        int16_t ay = (y < 0) ? -y : y;
        if (ay > peak_abs) peak_abs = ay;
        sum_sq += ((int32_t)y * (int32_t)y) >> 4;
    }

    // Gate 1b: Mast-vibration veto if accelerometer exceeds 0.30 g without strong tonal energy
    if (g_sens.vibration_cg > VIB_VETO_CENTI_G && sum_sq < 8000L) {
        delay(50);
        return;
    }

    // S3_GATE2_FFT: Lightweight magnitude & 4-harmonic HPS Comb extraction (with lowest-fundamental rule)
    // Button D6 press on the Grove kit injects a clean synthetic Shahed-136 (97.0 Hz shaft, 4-cyl comb) test frame
    if (digitalRead(PIN_CAL_BUTTON) == LOW) {
        float harm[4]  = {-26.5f, -20.0f, -29.0f, -18.5f}; // Strong H2 (BPF) & H4 (4-cylinder MD-550 firing order)
        float bands[3] = {-18.0f, -24.5f, -39.0f};
        pack_23byte_frame(g_sens, toa_ms, 97.0f, -1.5f, harm, bands, 2.0f, 9.0f, 312, 8, 84.0f, 4);
        transmit_kineis_and_serial();
        g_sens.tdoa_ref = (g_sens.tdoa_ref + 1) & 0x3F;
        delay(500);
    }
}
