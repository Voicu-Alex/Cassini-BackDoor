import numpy as np

from dtrack.measure import angles, angles_many, emission_point, jacobian, wrap

C = 340.0
NODE = np.array([1000.0, 2000.0, 20.0])


def test_emission_point_satisfies_the_delay_equation():
    p = NODE + np.array([1500.0, -700.0, 300.0])
    v = np.array([30.0, 40.0, -1.0])
    q, tau = emission_point(p, v, NODE, C)
    assert tau > 0
    assert abs(np.linalg.norm(q - NODE) - C * tau) < 1e-6
    assert np.allclose(q, p - v * tau)


def test_a_still_source_is_heard_where_it_is():
    p = NODE + np.array([0.0, 3400.0, 0.0])
    q, tau = emission_point(p, np.zeros(3), NODE, C)
    assert np.allclose(q, p) and abs(tau - 10.0) < 1e-9


def test_bearing_is_clockwise_from_north_and_points_at_the_source():
    def bearing(offset):
        x = np.concatenate([NODE + np.array(offset, dtype=float), np.zeros(3)])
        return np.degrees(angles(x, NODE, C)) % 360.0
    assert np.allclose(bearing([0, 1000, 0]), [0.0, 0.0])           # north
    assert np.allclose(bearing([1000, 0, 0]), [90.0, 0.0])          # east
    assert np.allclose(bearing([0, -1000, 0]), [180.0, 0.0])        # south
    assert np.allclose(bearing([-1000, 0, 1000]), [270.0, 45.0])    # west, 45 degrees up


def test_convergence_turns_grid_bearing_into_true_bearing():
    x = np.concatenate([NODE + np.array([0.0, 1000.0, 0.0]), np.zeros(3)])      # grid north of the node
    gamma = np.radians(1.15)
    assert abs(np.degrees(angles(x, NODE, C, gamma=gamma)[0]) - 1.15) < 1e-9


def test_a_moving_drone_is_heard_behind_its_position():
    """Drone 2 km north of the node, flying east at 51 m/s (185 km/h): the sound comes
    from where it was, which is west of where it is. The lag is close to asin(v / c)."""
    x = np.array([NODE[0], NODE[1] + 2000.0, NODE[2], 51.4, 0.0, 0.0])
    heard = np.degrees(wrap(angles(x, NODE, C)[0]))
    there = np.degrees(wrap(angles(x, NODE, C, use_delay=False)[0]))
    assert there == 0.0
    assert -9.0 < heard < -8.0
    assert abs(heard + np.degrees(np.arcsin(51.4 / C))) < 0.2


def test_lag_looks_back_along_the_velocity():
    x = np.array([NODE[0] + 500.0, NODE[1] + 1500.0, 320.0, 40.0, -20.0, 0.0])
    earlier = x.copy()
    earlier[:3] -= 3.0 * x[3:]
    assert np.allclose(angles(x, NODE, C, lag=-3.0), angles(earlier, NODE, C))


def test_many_equals_one():
    rng = np.random.default_rng(0)
    X = np.column_stack([NODE + rng.normal(0, 1500, (50, 3)) + [0, 0, 1600], rng.normal(0, 40, (50, 3))])
    many = angles_many(X, NODE, C, 0.02, -1.5)
    one = np.array([angles(x, NODE, C, 0.02, -1.5) for x in X])
    assert np.allclose(wrap(many - one), 0.0, atol=1e-12)


def test_jacobian_sees_cross_range_motion_as_one_over_range():
    x = np.array([NODE[0], NODE[1] + 2000.0, NODE[2], 0.0, 0.0, 0.0])
    H = jacobian(x, NODE, C)
    assert H.shape == (2, 6)
    assert abs(H[0, 0] - 1.0 / 2000.0) < 1e-6          # bearing changes with east
    assert abs(H[0, 1]) < 1e-9                         # not with north (along the line of sight)
