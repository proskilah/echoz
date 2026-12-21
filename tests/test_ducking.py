from echoz.core.audio_service import step_volume
from echoz.core.ducking import DuckingEngine, DuckingParams

P = DuckingParams(reduce_to=0.3, threshold=0.05, attack=0.1, release=0.5, hold=0.2)


def run(engine, seconds, peak, vols, t0=0.0, dt=0.02):
    t = t0
    for _ in range(int(seconds / dt)):
        t += dt
        engine.update(t, dt, peak, P)
        for k, v in engine.compute(vols).items():
            vols[k] = v
    return t


def test_ducks_and_recovers_to_user_volume():
    e = DuckingEngine()
    vols = {"spotify": 0.6}
    t = run(e, 0.5, 0.0, vols)
    assert abs(vols["spotify"] - 0.6) < 1e-6
    t = run(e, 0.5, 0.4, vols, t)                 # alguien habla
    assert e.ducking and abs(vols["spotify"] - 0.18) < 0.01
    t = run(e, 0.1, 0.0, vols, t)                 # silencio corto: hold
    assert e.ducking
    run(e, 1.5, 0.0, vols, t)                     # se recupera
    assert not e.ducking and abs(vols["spotify"] - 0.6) < 0.01


def test_manual_change_while_ducked_becomes_new_base():
    e = DuckingEngine()
    vols = {"spotify": 0.5}
    t = run(e, 0.5, 0.4, vols)
    assert abs(vols["spotify"] - 0.15) < 0.01
    vols["spotify"] = 0.24                        # el usuario sube a mano durante el ducking
    t = run(e, 0.1, 0.4, vols, t)
    assert abs(e.base["spotify"] - 0.8) < 0.02
    run(e, 2.0, 0.0, vols, t)
    assert abs(vols["spotify"] - 0.8) < 0.02


def test_first_seen_while_ducked_uses_real_volume():
    e = DuckingEngine()
    run(e, 0.5, 0.4, {})
    vols = {"spotify": 0.5}
    run(e, 0.1, 0.4, vols, 1.0)
    assert abs(e.base["spotify"] - 0.5) < 1e-6
    assert vols["spotify"] < 0.2


def test_restore():
    e = DuckingEngine()
    vols = {"spotify": 0.7}
    run(e, 0.5, 0.4, vols)
    assert e.restore() == {"spotify": 0.7}
    assert e.multiplier == 1.0


def test_step_volume():
    assert step_volume(0.47, True, 5) == 0.50
    assert step_volume(0.50, False, 5) == 0.45
    assert step_volume(0.12, False, 5) == 0.10
    assert step_volume(0.10, False, 5) == 0.08
    assert step_volume(0.08, True, 5) == 0.10
    assert step_volume(0.10, True, 5) == 0.15
    assert step_volume(0.99, True, 5) == 1.0
    assert step_volume(0.01, False, 5) == 0.0
