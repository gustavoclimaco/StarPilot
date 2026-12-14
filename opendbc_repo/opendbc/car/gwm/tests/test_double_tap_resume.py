"""Two taps of the activation stalk restore the set speed; one tap never does.

The gesture overlaps with how the car is normally engaged - 4 of the 9
activations on route 0000004c--e979d5991d were already double taps - so the
cases that matter here are the ones that must NOT restore.
"""
from collections import defaultdict

import pytest

from opendbc.car import Bus, structs
from opendbc.car.gwm.carstate import CarState, DOUBLE_TAP_WINDOW
from opendbc.car.gwm.interface import CarInterface
from opendbc.car.gwm.values import CAR


class StubParser:
  """Every signal reads 0 unless the test sets it."""
  def __init__(self):
    self.vl = defaultdict(lambda: defaultdict(float))
    self.vl_all = defaultdict(lambda: defaultdict(list))
    self.can_valid = True
    self.ts_nanos = defaultdict(lambda: defaultdict(int))


def make_carstate():
  CP = CarInterface.get_non_essential_params(CAR.GWM_HAVAL_H6)
  return CarState(CP), StubParser(), StubParser()


def step(cs, cp, cp_cam, pulled, frames=1):
  for _ in range(frames):
    cp.vl["STEER_AND_AP_STALK"]["AP_ENABLE_COMMAND"] = 1 if pulled else 0
    cs.update({Bus.pt: cp, Bus.cam: cp_cam})


def tap(cs, cp, cp_cam, hold=15, gap=10):
  """One tap: ~0.15 s pull then ~0.10 s released, the measured stock shape."""
  step(cs, cp, cp_cam, True, hold)
  step(cs, cp, cp_cam, False, gap)


def test_single_tap_engages_without_restoring():
  cs, cp, cp_cam = make_carstate()
  tap(cs, cp, cp_cam)
  assert cs.main_on and cs.acc_enabled
  assert not cs.resume_prev_speed_request


def test_cold_engage_double_tap_does_not_restore():
  # The common way the car gets engaged. Must stay a plain engage.
  cs, cp, cp_cam = make_carstate()
  tap(cs, cp, cp_cam)
  tap(cs, cp, cp_cam)
  assert cs.main_on
  assert not cs.resume_prev_speed_request, "cold double tap restored the set speed"


def test_double_tap_while_on_restores():
  cs, cp, cp_cam = make_carstate()
  tap(cs, cp, cp_cam)                       # engage
  step(cs, cp, cp_cam, False, 200)          # settle well past the window
  tap(cs, cp, cp_cam)
  tap(cs, cp, cp_cam)
  assert cs.resume_prev_speed_request


def test_slow_taps_do_not_restore():
  cs, cp, cp_cam = make_carstate()
  tap(cs, cp, cp_cam)
  step(cs, cp, cp_cam, False, 200)
  tap(cs, cp, cp_cam)
  step(cs, cp, cp_cam, False, DOUBLE_TAP_WINDOW + 5)
  tap(cs, cp, cp_cam)
  assert not cs.resume_prev_speed_request


def test_triple_tap_restores_once():
  cs, cp, cp_cam = make_carstate()
  tap(cs, cp, cp_cam)
  step(cs, cp, cp_cam, False, 200)
  tap(cs, cp, cp_cam)
  tap(cs, cp, cp_cam)
  assert cs.resume_prev_speed_request
  cs.resume_prev_speed_request = False      # CarController consumes it
  tap(cs, cp, cp_cam)
  assert not cs.resume_prev_speed_request, "third tap chained a second restore"


def test_double_tap_after_brake_restores():
  # The brake clears acc_enabled but leaves main_on latched, which is the whole
  # point of Always On Lateral - and restoring the speed there is the gesture's
  # most useful case, so it must still fire.
  cs, cp, cp_cam = make_carstate()
  tap(cs, cp, cp_cam)
  step(cs, cp, cp_cam, False, 200)
  cp.vl["BRAKE2"]["PEDAL_BRAKE_PRESSED"] = 1
  step(cs, cp, cp_cam, False, 10)
  assert cs.main_on and not cs.acc_enabled
  cp.vl["BRAKE2"]["PEDAL_BRAKE_PRESSED"] = 0
  tap(cs, cp, cp_cam)
  tap(cs, cp, cp_cam)
  assert cs.resume_prev_speed_request


def test_double_tap_after_cancel_does_not_restore():
  # A stalk cancel drops main_on, so the next pair is a cold engage again.
  cs, cp, cp_cam = make_carstate()
  tap(cs, cp, cp_cam)
  step(cs, cp, cp_cam, False, 200)
  cp.vl["STEER_AND_AP_STALK"]["AP_CANCEL_COMMAND"] = 1
  step(cs, cp, cp_cam, False, 5)
  cp.vl["STEER_AND_AP_STALK"]["AP_CANCEL_COMMAND"] = 0
  assert not cs.main_on
  tap(cs, cp, cp_cam)
  tap(cs, cp, cp_cam)
  assert not cs.resume_prev_speed_request


if __name__ == "__main__":
  pytest.main([__file__])
