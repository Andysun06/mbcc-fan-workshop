#!/usr/bin/env python3
"""Calculate single-featured banner odds under user-supplied, verified rules."""

import argparse
import json


def convolve(left, right):
    result = [0.0] * (len(left) + len(right) - 1)
    for left_index, left_mass in enumerate(left):
        if left_mass:
            for right_index, right_mass in enumerate(right):
                result[left_index + right_index] += left_mass * right_mass
    return result


def s_distribution(rates):
    survival = 1.0
    result = [0.0]
    for probability in rates:
        result.append(survival * probability)
        survival *= 1 - probability
    return result


def featured_distribution(first_s, fresh_s, featured, guaranteed):
    if guaranteed:
        return first_s
    lost_then_featured = convolve(first_s, fresh_s)
    for draws, mass in enumerate(lost_then_featured):
        first_hit = first_s[draws] if draws < len(first_s) else 0.0
        lost_then_featured[draws] = featured * first_hit + (1 - featured) * mass
    return lost_then_featured


def parse_rates(bands, hard_pity):
    rates = []
    for band in bands:
        until, raw_probability = band.split(":", 1)
        end = int(until)
        probability = float(raw_probability)
        if not len(rates) < end <= hard_pity or not 0 < probability <= 1:
            raise ValueError("Use increasing end pulls and probabilities in (0, 1].")
        rates.extend([probability] * (end - len(rates)))
    if len(rates) != hard_pity or rates[-1] != 1 or 1 in rates[:-1]:
        raise ValueError("The final pull must be the first with probability 1.")
    return rates


def calculate(hard_pity, pity, guaranteed, copies, budgets, rates=None, featured=None):
    requested = set(copies)
    final_target = max(requested)
    model = rates is not None and featured is not None
    result = {"hard_pity": hard_pity, "pity": pity, "guaranteed": guaranteed, "targets": []}
    if model:
        fresh_s = s_distribution(rates)
        result["expected_pulls_any_s_from_zero"] = round(
            sum(draws * mass for draws, mass in enumerate(fresh_s)), 3
        )
        first_s = s_distribution(rates[pity:])
        featured_after_reset = featured_distribution(fresh_s, fresh_s, featured, False)
        distribution = featured_distribution(first_s, fresh_s, featured, guaranteed)

    for target in range(1, final_target + 1):
        if target in requested:
            worst = (2 * target - guaranteed) * hard_pity - pity
            summary = {
                "copies": target,
                "best_possible": target,
                "hard_maximum": worst,
                "guaranteed_by_budget": {budget: budget >= worst for budget in budgets},
            }
            if model:
                cdf = []
                cumulative_mass = 0.0
                for mass in distribution:
                    cumulative_mass += mass
                    cdf.append(cumulative_mass)
                summary.update(
                    mean=round(sum(draws * mass for draws, mass in enumerate(distribution)), 3),
                    p90=next(draws for draws, chance in enumerate(cdf) if chance >= 0.90),
                    p95=next(draws for draws, chance in enumerate(cdf) if chance >= 0.95),
                    chance_by_budget={
                        budget: 1.0 if budget >= worst else min(cdf[budget], 1.0)
                        for budget in budgets
                    },
                    miss_chance_by_budget={
                        budget: sum(distribution[budget + 1:])
                        for budget in budgets
                    },
                )
            result["targets"].append(summary)
        if model and target < final_target:
            distribution = convolve(distribution, featured_after_reset)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hard-pity", type=int, required=True, help="Maximum pulls to any S from zero pity.")
    parser.add_argument("--pity", type=int, required=True, help="Current consecutive pulls without an S.")
    parser.add_argument("--guaranteed", action="store_true", help="The next S is the single featured target.")
    parser.add_argument("--copies", type=int, nargs="+", required=True, help="One or more additional featured copy counts.")
    parser.add_argument("--budget", type=int, nargs="+", default=[], help="One or more current-pool spending limits.")
    parser.add_argument("--rates", nargs="+", help="Verified per-pull S probability bands as end_pull:probability.")
    parser.add_argument("--featured", type=float, help="Probability an unguaranteed S is the featured target.")
    args = parser.parse_args()
    if not 1 <= args.hard_pity <= 500 or not 0 <= args.pity < args.hard_pity:
        parser.error("Require 0 <= pity < hard pity <= 500.")
    if any(not 1 <= copies <= 6 for copies in args.copies) or any(budget < 0 for budget in args.budget):
        parser.error("Require copy counts from 1 to 6 and non-negative budgets.")
    if (args.rates is None) != (args.featured is None):
        parser.error("Pass both rates and featured probability, or omit both for bounds only.")
    if args.featured is not None and not 0 < args.featured < 1:
        parser.error("Require a featured probability strictly between 0 and 1 for this model.")
    try:
        rates = parse_rates(args.rates, args.hard_pity) if args.rates else None
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps(calculate(
        args.hard_pity, args.pity, args.guaranteed, args.copies, args.budget, rates, args.featured
    ), indent=2))


if __name__ == "__main__":
    main()
