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
  # Only distance_personality for now, which is what makes card.py build the
  # follow-distance tracker that reads our gap buttonEvents.
  #
  # runtime_supported is deliberately OFF. Turning it on sets aol_replay, and
  # controlsd then lists 'aolAxisState' and 'aolSafetyWire' in its *required*
  # services - they are not in the optional/ignore set there. pandad only
  # publishes a valid aolSafetyWire from a panda axis status, which needs an
  # AolSafetyPolicy registered in opendbc/safety/modes/gwm.h; without one the
  # wire never goes valid, controlsd stops validating, selfdrived sees
  # controlsState invalid and raises commIssue as noEntry + softDisable. That
  # was measured on route 00000005--3fb9b5466e: commIssue continuously from
  # 13s to 195s and selfdriveState stuck at disabled for the whole drive.
  #
  # So AOL needs the panda side first. The host-side fallback is real -
  # lateral_controls_allowed() returns plain controls_allowed when aol_policy
  # is NULL, and gwm.h already holds that latch across a brake press - but the
  # host AOL runtime will not run on that fallback alone.
  return AolVehiclePolicy(distance_personality=admitted,
                          lkas_button_supported=False)


def native_profile_supported(model: int, param: int) -> bool:
  return model == int(structs.CarParams.SafetyModel.gwm) and param == int(GwmFlags.LONG_CONTROL)


def native_accepts_cp(cp, model: int, param: int) -> bool:
  return _admitted(cp) and native_profile_supported(model, param)
