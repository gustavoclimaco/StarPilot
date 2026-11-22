"""GWM Haval H6 GT: the physical stalk owns engagement, so lateral follows the latch.

Deliberately minimal. This port does not implement the intent/axis model, so
intent_supported, explicit_latch and ordinary_axis_ack_required stay off and the
host keeps its own lateral decision. The panda needs nothing extra: with no
AolSafetyPolicy registered, lateral_controls_allowed() falls back to plain
controls_allowed, and opendbc/safety/modes/gwm.h already holds that latch across
a brake press - only the stalk-down cancel clears it. That is the same shape the
behaviour had before this codebase split the axes.
"""
from opendbc.car import structs
from opendbc.car.gwm.values import CAR, GwmFlags
from openpilot.starpilot.aol.policy import AolVehiclePolicy


def _admitted(cp) -> bool:
  """One platform, one safety word. Anything else gets no authority."""
  try:
    return bool(cp.carFingerprint == CAR.GWM_HAVAL_H6 and
                len(cp.safetyConfigs) == 1 and
                int(cp.safetyConfigs[0].safetyParam) == int(GwmFlags.LONG_CONTROL) and
                cp.openpilotLongitudinalControl)
  except (AttributeError, TypeError, ValueError, IndexError):
    return False


def policy_for(cp) -> AolVehiclePolicy:
  admitted = _admitted(cp)
  # runtime_supported + normal_runtime_supported + physical_stalk_owner is what
  # feature_runtime.enabled() needs to turn AOL on without a per-axis opt-in;
  # tesla uses the same stalk-owner path. distance_personality is what makes
  # card.py build the follow-distance tracker that reads our gap buttonEvents.
  return AolVehiclePolicy(runtime_supported=admitted,
                          normal_runtime_supported=admitted,
                          physical_stalk_owner=admitted,
                          distance_personality=admitted,
                          lkas_button_supported=False)


def native_profile_supported(model: int, param: int) -> bool:
  return model == int(structs.CarParams.SafetyModel.gwm) and param == int(GwmFlags.LONG_CONTROL)


def native_accepts_cp(cp, model: int, param: int) -> bool:
  return _admitted(cp) and native_profile_supported(model, param)
