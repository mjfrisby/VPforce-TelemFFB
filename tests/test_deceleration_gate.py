"""The deceleration effect's motion gate reads ground speed, not an airspeed:
an indicated airspeed reads 0 while the aircraft still rolls."""
from tests.framework.base import BaseTelemetryEffectTestCase
from telemffb.sim.BaseTelemetryData import BaseTelemetryData
from telemffb.sim.base.DecelerationEffectMixIn import DecelerationEffectMixIn
from telemffb.utils import Smoother


class TestDecelerationGate(BaseTelemetryEffectTestCase):
    def _inst(self):
        inst = self.create_test_instance(DecelerationEffectMixIn)
        inst.deceleration_effect_enable = 1
        inst.smoother = Smoother()  # created by a sibling mixin in the real MRO
        return inst

    def _frame(self, decel_g, **kw):
        t = BaseTelemetryData({"WeightOnWheels": [0.2, 0.4, 0.4], "AccBody": [0.0, 0.0, -decel_g]})
        t.update(kw)
        return t

    def _run(self, inst, frames):
        for i, frame in enumerate(frames):
            # a different acceleration every frame so the change detector lets the frame through
            frame["AccBody"][2] -= i * 1e-4
            inst.ac_update_decel_effect(frame)
            inst._last_telem_data = frame

    def test_the_push_holds_while_ground_speed_is_nonzero_and_ias_reads_zero(self):
        inst = self._inst()
        self._run(inst, [self._frame(0.3, IAS=0.0, GroundSpeed=4.0) for _ in range(8)])
        eff = self.mock_effects.get("decel")
        assert eff is not None and eff._magnitude > 0

    def test_the_push_is_disposed_once_ground_speed_is_zero(self):
        inst = self._inst()
        self._run(inst, [self._frame(0.3, IAS=0.0, GroundSpeed=4.0) for _ in range(8)])
        self._run(inst, [self._frame(0.3, IAS=0.0, GroundSpeed=0.0)])
        assert self.mock_effects.get("decel") is None

    def test_ias_stands_in_where_no_ground_speed_is_sent(self):
        inst = self._inst()
        self._run(inst, [self._frame(0.3, IAS=5.0) for _ in range(8)])
        assert self.mock_effects.get("decel") is not None
        self._run(inst, [self._frame(0.3, IAS=0.0)])
        assert self.mock_effects.get("decel") is None
