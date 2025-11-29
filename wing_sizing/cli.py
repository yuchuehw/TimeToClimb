"""Simple command line interface: prints a fact-sheet by default."""
import argparse
import json
import os
import glob
from typing import Optional

from .io import read_inputs
from .optimizer import scan_wing_area, find_best_wing
from .performance import performance_metrics


def _find_first_data_file() -> Optional[str]:
    pkg_dir = os.path.dirname(__file__)
    project_root = os.path.abspath(os.path.join(pkg_dir, '..'))
    data_dir = os.path.join(project_root, 'data')
    if not os.path.isdir(data_dir):
        return None
    # look for files directly in data
    candidates = []
    for entry in os.listdir(data_dir):
        path = os.path.join(data_dir, entry)
        if os.path.isfile(path):
            candidates.append(path)
    if not candidates:
        pattern = os.path.join(data_dir, '**', '*.*')
        candidates = [p for p in glob.glob(pattern, recursive=True) if os.path.isfile(p)]
    candidates.sort()
    return candidates[0] if candidates else None


def _format_time_or_na(climb_time, feasible):
    if not feasible:
        return 'N/A (infeasible)'
    # if climb_time is absurdly large treat as infeasible
    if climb_time is None or climb_time <= 0 or climb_time > 1e6:
        return 'N/A'
    return f"{climb_time:.1f} s"


def _pretty_print_fact_sheet(inputs, best_result, perf):
    print('\n=== Wing Sizing Fact Sheet ===\n')
    print('Input parameters:')
    for k, v in vars(inputs).items():
        print(f'  {k}: {v}')
    print('\nOptimized result:')
    feasible = best_result.details.get('feasible') if best_result.details else None
    if not feasible:
        # If optimizer provided a variation candidate or suggestions, present them instead of a blunt message
        suggestion_flag = best_result.details.get('suggestion') if best_result.details else None
        suggestions = best_result.details.get('suggestions') if best_result.details else None
        if suggestion_flag == 'design_variation_found':
            print('  Optimizer suggests the following variation that may meet constraints:')
            # show details of the suggested variant
            for k, v in best_result.details.items():
                if k in ('variation', 'suggestion'):
                    print(f'  {k}: {v}')
            # if perf data is available, print an abbreviated performance summary
            if perf:
                print('  Suggested performance (approx):')
                print(f"    L/D: {perf.get('L_over_D'):.2f} | V_rot: {perf.get('V_rot_m_s'):.1f} m/s | takeoff_run: {perf.get('takeoff_run_m'):.1f} m")
        elif suggestions:
            print('  Optimizer suggestions to reach feasibility:')
            for s in suggestions:
                print(f"    - {s.get('action')}: {s.get('note')}")
        else:
            print('  No automatic suggestions are available; consider the diagnostics below and try increasing wing area, reducing payload, or increasing thrust.')
        # always print diagnostics (best attempt) for transparency
        if best_result.details:
            print('\nDiagnostics (best attempt):')
            for k, v in best_result.details.items():
                # avoid printing huge penalty numbers directly
                if k == 'climb_time_final' and isinstance(v, (int, float)) and v > 1e6:
                    print(f'  {k}: N/A (infeasible)')
                else:
                    print(f'  {k}: {v}')
    else:
        print(f"  wing_area: {best_result.wing_area:.1f} ft^2")
        print(f"  climb_time: {_format_time_or_na(best_result.climb_time, feasible)}")
        print(f"  climb_time_minutes: {best_result.climb_time / 60.0:.2f} min")
        print(f"  feasible: {feasible}")
        print('\nPerformance matrix:')
        print(f"  L/D (cruise): {perf.get('L_over_D'):.2f}")
        print(f"  SFC: {perf.get('sfc'):.3f} lb/(lb·hr)")
        print(f"  fuel_flow: {perf.get('fuel_flow_lb_hr'):.1f} lb/hr")
        print(f"  total_thrust: {perf.get('total_thrust_lbs'):.1f} lbs")
        print(f"  wing_loading: {perf.get('wing_loading_lb_ft2'):.1f} lb/ft^2")
        print(f"  V_rot: {perf.get('V_rot_ft_s'):.1f} ft/s ({perf.get('V_rot_knots'):.1f} knots)")
        print(f"  takeoff_run: {perf.get('takeoff_run_ft'):.1f} ft")
        # additional diagnostics
        print('\nDiagnostics:')
        if best_result.details:
            for k, v in best_result.details.items():
                print(f'  {k}: {v}')
    print('\n===============================\n')


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog='wing_sizing')
    p.add_argument('--input', '-i', required=False)
    p.add_argument('--min-S', type=float, default=500.0, help='Minimum wing area in ft^2')
    p.add_argument('--max-S', type=float, default=2000.0, help='Maximum wing area in ft^2')
    p.add_argument('--step', type=float, default=50.0, help='Wing area step size in ft^2')
    p.add_argument('--out', '-o')
    p.add_argument('--top', type=int, default=1, help='How many top candidates to print (default=1)')
    args = p.parse_args(argv)

    input_path = args.input
    if not input_path:
        input_path = _find_first_data_file()
        if not input_path:
            # fallback to packaged sample
            pkg_dir = os.path.dirname(__file__)
            project_root = os.path.abspath(os.path.join(pkg_dir, '..'))
            input_path = os.path.join(project_root, 'data', 'samples', 'sample_input.json')
    print(f'Using input file: {input_path}')

    inputs = read_inputs(input_path)

    # find best wing (uses realistic constraints inside optimizer)
    best = find_best_wing(inputs, bounds=(args.min_S, args.max_S), step=args.step)

    # compute performance metrics for the best candidate if feasible
    perf = performance_metrics(inputs, best.wing_area) if (best.details and best.details.get('feasible')) else {}

    # print a human-friendly fact sheet
    _pretty_print_fact_sheet(inputs, best, perf)

    # If user asked for top > 1, also print a short table of the top candidates
    if args.top and args.top > 1:
        results = scan_wing_area(inputs, wing_area_range=(args.min_S, args.max_S), step=args.step)
        results_sorted = sorted(results, key=lambda r: (not (r.details and r.details.get('feasible')), r.climb_time))
        print('\nTop candidates:')
        for r in results_sorted[: args.top]:
            feasible_r = r.details.get('feasible') if r.details else False
            time_str = _format_time_or_na(r.climb_time, feasible_r)
            print(f"  S={r.wing_area} m^2 | time={time_str} | feasible={feasible_r}")

    # write enriched JSON results if requested
    if args.out:
        out_obj = {
            'input_file': input_path,
            'inputs': vars(inputs),
            'best': {
                'wing_area': best.wing_area,
                'climb_time': None if not (best.details and best.details.get('feasible')) else best.climb_time,
                'details': best.details,
            },
            'performance': perf,
        }
        # write to file using write of JSON string to avoid type warning
        with open(args.out, 'w', encoding='utf-8') as f:
            f.write(json.dumps(out_obj, indent=2))
        print(f'Wrote detailed results to {args.out}')

    return 0
