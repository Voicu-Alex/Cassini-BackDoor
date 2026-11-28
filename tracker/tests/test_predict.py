import numpy as np

from dtrack.predict import ForecastConfig, forecast, straight_line
from dtrack.sites import Site

SITE = Site(site_id="S-001", name="test", tier=1, ring_m=3000.0, east=0.0, north=0.0)
OTHER = Site(site_id="S-002", name="other", tier=2, ring_m=3000.0, east=30000.0, north=0.0)


def _draw(pos, vel, n=1500, spread=30.0, vspread=1.0, seed=0):
    rng = np.random.default_rng(seed)
    return np.column_stack([pos[0] + spread * rng.standard_normal(n), pos[1] + spread * rng.standard_normal(n),
                            vel[0] + vspread * rng.standard_normal(n), vel[1] + vspread * rng.standard_normal(n),
                            np.zeros(n)])


def test_a_drone_flying_at_a_site_reaches_it_on_time():
    draw = _draw((0.0, 10000.0), (0.0, -50.0))             # 10 km north, flying south at 50 m/s
    fc = forecast(draw, [SITE, OTHER], [60, 300, 600], ForecastConfig(), np.random.default_rng(1))
    p, eta = fc.reach(0.0, 600.0)
    assert p[0] > 0.9 and p[1] < 0.05
    assert abs(eta[0] - 140.0) < 15.0                      # 7 km to the ring at 50 m/s
    assert fc.p_dest[0] > 0.6


def test_a_drone_flying_away_threatens_nothing():
    draw = _draw((0.0, 10000.0), (0.0, 50.0))
    fc = forecast(draw, [SITE], [600], ForecastConfig(), np.random.default_rng(1))
    p, _ = fc.reach(0.0, 600.0)
    assert p[0] < 0.05


def test_the_region_grows_with_the_lead_time():
    draw = _draw((20000.0, 30000.0), (0.0, -45.0))
    fc = forecast(draw, [SITE, OTHER], [0, 60, 300, 600], ForecastConfig(), np.random.default_rng(2))
    radii = [fc.radius90(i) for i in range(4)]
    assert radii == sorted(radii) and radii[0] < 100.0 and radii[-1] > 1000.0
    assert fc.samples.shape == (4, 1500, 2)


def test_a_sample_already_inside_counts_with_eta_zero():
    draw = _draw((500.0, 500.0), (10.0, 10.0))
    fc = forecast(draw, [SITE], [60], ForecastConfig(), np.random.default_rng(3))
    p, eta = fc.reach(0.0, 600.0)
    assert p[0] == 1.0 and eta[0] == 0.0


def test_no_sites_is_fine():
    draw = _draw((0.0, 0.0), (30.0, 30.0))
    fc = forecast(draw, [], [60, 300], ForecastConfig(), np.random.default_rng(4))
    assert fc.p_none == 1.0 and fc.reach()[0].size == 0
    assert np.allclose(fc.centre(0), [1800.0, 1800.0], atol=150.0)


def test_same_seed_same_answer():
    draw = _draw((5000.0, 20000.0), (-10.0, -40.0))
    a = forecast(draw, [SITE, OTHER], [300], ForecastConfig(), np.random.default_rng(5))
    b = forecast(draw, [SITE, OTHER], [300], ForecastConfig(), np.random.default_rng(5))
    assert np.array_equal(a.samples, b.samples)


def test_straight_line_baseline():
    x = np.array([100.0, 200.0, 300.0, 10.0, -20.0, 0.0])
    assert np.allclose(straight_line(x, 60.0), [700.0, -1000.0])


def test_samples_can_follow_the_course_made_good_instead_of_the_heading_now():
    """A weaving drone: heading south-west right now, but going south over the last minute."""
    draw = _draw((0.0, 20000.0), (-25.0, -38.0))
    cfg = ForecastConfig(course_share=1.0)
    fc = forecast(draw, [], [120], cfg, np.random.default_rng(6), made_good=(0.0, -45.0, 2.0))
    assert np.allclose(fc.centre(0), [0.0, 20000.0 - 45.0 * 120.0], atol=200.0)
    half = forecast(draw, [], [120], ForecastConfig(course_share=0.5), np.random.default_rng(6),
                    made_good=(0.0, -45.0, 2.0))
    west = half.samples[0][:, 0] < -1500.0                  # the samples that kept the heading now
    assert 0.4 < west.mean() < 0.6
    same = forecast(draw, [], [120], ForecastConfig(course_share=0.5), np.random.default_rng(6), made_good=None)
    assert same.samples[0][:, 0].mean() < -2500.0           # without a course every sample keeps its heading
