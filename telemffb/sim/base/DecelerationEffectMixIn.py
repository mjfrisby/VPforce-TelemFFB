import logging

import telemffb.utils as utils
from telemffb.sim.base.AircraftEffectUtilsBase import AircraftEffectUtilsBase
from telemffb.sim.BaseTelemetryData import BaseTelemetryData


class DecelerationEffectMixIn(AircraftEffectUtilsBase):
    """Mixin for deceleration/decel related configuration, runtime state and handler.

    Moves the deceleration effect behavior out of AircraftBase so per-instance
    state (last speed etc.) is initialised here and the AircraftBase remains a
    thin delegator.
    """
    # Beta effects - set to 1 to enable
    deceleration_effect_enable = 0
    deceleration_effect_enable_areyoureallysure = 0
    deceleration_max_force = 0.5
    decel_scale_factor = 1
    decel_invert_force = False
    decel_airborne_disable: bool = True

    def __init__(self, *args, **kwargs):
        # cooperative init for mixin ordering
        super().__init__(*args, **kwargs)
        # per-instance runtime state used by decel effect
        self.last_speed = None
        self.last_y_gs = 0

    def ac_update_decel_effect(self, telem_data: BaseTelemetryData):
        """Apply forward (deceleration) constant force to joystick.

        Telemetry:
            Read: WeightOnWheels    - List[float] (compression 0.0–1.0); summed; selects
                                      airborne vs ground mode
                  GroundSpeed       - float (m/s); the effect is disposed once the
                                      aircraft has stopped; IAS stands in where the
                                      producer sends no ground speed (IL-2)
                  AccBody[2]        - float (g); net longitudinal acceleration, forward
                                      positive, every sim
                  Speedbrake        - float (0.0–1.0); scales the airborne force where
                                      the sim reports it
            Written: decel_g_smooth (float, g; 8-sample smoothed decel G)
        """
        if not self.deceleration_effect_enable or not self.is_joystick():
            self.effects.dispose("decel")
            return

        wow = sum(telem_data.WeightOnWheels or [0, 0, 0], 0)
        if not wow and self.decel_airborne_disable:
            # When off ground, dispose effect and return
            self.effects.dispose('decel')
            return

        # the airframe's net longitudinal acceleration, gravity removed at the
        # producer, so a nose-high attitude adds nothing
        y_gs = (telem_data.AccBody or [0, 0, 0])[2]
        last_y_gs = (self._last_telem_data.AccBody or [0, 0, 0])[2]
        delta_y = abs(y_gs) - abs(last_y_gs)

        if not self.anything_has_changed("decel", y_gs):
            return

        if abs(delta_y) > 3:  # If the per-frame rate of change is greater than 3 Gs, we have likely crashed and telemetry is violently spiking.. do not play effect:
            return

        # a motion gate, not a dynamic-pressure one: an indicated airspeed
        # reads 0 while the aircraft still rolls
        moving = telem_data.GroundSpeed
        if moving is None:
            moving = telem_data.IAS
        if not moving:
            self.effects.dispose("decel")
            return
        avg_y_gs = self.smoother.get_average("y_gs", y_gs, sample_size=8)

        self.telem_data.decel_g_smooth = avg_y_gs

        max_gs = self.deceleration_max_force

        dir = 180 if not self.decel_invert_force else 0

        if (avg_y_gs < -0.03 < 500):  # Don't play effect for very small, or very large (crash) force values, or no weight on wheels
            if abs(avg_y_gs) > max_gs:
                avg_y_gs = -max_gs

            avg_y_gs = utils.clamp(abs(avg_y_gs) * self.decel_scale_factor, 0, 1)
            if not wow:
                # airborne, the push follows the speedbrake where the sim reports one
                sb = telem_data.get("Speedbrake")
                if sb is not None:
                    avg_y_gs = avg_y_gs * sb
            logging.debug(f"y_gs = {y_gs} avg_y_gs = {avg_y_gs}")
            self.effects["decel"].constant(abs(avg_y_gs), direction=dir).start()
        else:
            self.effects.dispose("decel")

    def on_telemetry(self, telem_data: BaseTelemetryData):
        super().on_telemetry(telem_data)
        self.ac_update_decel_effect(telem_data)