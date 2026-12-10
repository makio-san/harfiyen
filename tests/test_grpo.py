import pytest

from harfiyen.grpo import advantages, moving_mean, prompt_schedule, reward_trend, step_summary


def test_advantages_are_zero_mean_and_unit_scale():
    adv = advantages([1.0, 0.0, 0.0, 1.0])
    assert adv == [1.0, -1.0, -1.0, 1.0]
    adv = advantages([1.0, 0.5, 0.0])
    assert sum(adv) == pytest.approx(0.0)
    assert adv[0] > adv[1] > adv[2]


def test_a_group_with_equal_rewards_teaches_nothing():
    assert advantages([1.0] * 8) == [0.0] * 8
    assert advantages([0.0] * 8) == [0.0] * 8
    assert advantages([]) == []


def test_schedule_is_deterministic_and_uses_prompts_evenly():
    a = prompt_schedule(10, 6, 4, seed=0)
    assert a == prompt_schedule(10, 6, 4, seed=0)
    assert a != prompt_schedule(10, 6, 4, seed=1)
    assert len(a) == 6 and all(len(step) == 4 for step in a)
    flat = [i for step in a for i in step]
    assert sorted(flat[:10]) == list(range(10))  # ilk tur her isteği bir kez kullanır
    assert max(flat.count(i) for i in range(10)) - min(flat.count(i) for i in range(10)) <= 1


def test_step_summary_counts_rewards_guards_and_truncation():
    s = step_summary(
        rewards=[[1.0, 0.0], [0.5, 0.5]],
        guard_hits=[["loop"], [], [], ["loop", "truncated"]],
        lengths=[10, 20, 30, 40],
        truncated=[False, False, False, True],
    )
    assert s["n_samples"] == 4 and s["reward_mean"] == 0.5 and s["reward_full"] == 0.25
    assert s["informative_groups"] == 0.5  # ikinci grupta ödüller eşit
    assert s["truncated"] == 0.25 and s["mean_tokens"] == 25.0
    assert s["guards"] == {"loop": 2, "truncated": 1}


def test_moving_mean():
    assert moving_mean([1, 2, 3, 4], 2) == [1.0, 1.5, 2.5, 3.5]


def test_reward_trend_needs_enough_steps():
    assert reward_trend([{"reward_mean": 0.5}] * 10, window=20)["enough"] is False
    log = [{"reward_mean": 0.4}] * 20 + [{"reward_mean": 0.6}] * 20
    t = reward_trend(log, window=20)
    assert t["enough"] and t["first"] == 0.4 and t["last"] == 0.6 and t["gain"] == 0.2


def test_pilot_report_compares_first_and_last_steps():
    from harfiyen.grpo import pilot_report

    row = lambda r, t, g: {"step": 1, "reward_mean": r, "reward_full": r / 2, "truncated": t, "mean_tokens": 100.0, "informative_groups": 0.5, "guards": g}  # noqa: E731
    log = [row(0.4, 0.2, {"loop": 1})] * 20 + [row(0.6, 0.1, {})] * 20 + [{"phase": "sft", "step": 1, "loss": 1.0}]
    rep = pilot_report(log, window=20)
    assert rep["n_steps"] == 40
    assert rep["reward_mean"] == {"first": 0.4, "last": 0.6}
    assert rep["truncated"] == {"first": 0.2, "last": 0.1}
    assert rep["guards"] == {"first": {"loop": 20}, "last": {}}
    assert rep["trend"]["gain"] == 0.2
    assert pilot_report([]) == {"n_steps": 0}
