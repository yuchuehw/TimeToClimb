# Optimizer Convergence Issue - Root Cause Analysis

## Problem
The optimizer was not converging even with payload = 0.

## Root Causes Found

### 1. **Weight Constraint Conflict** (CRITICAL)
The sample input had conflicting weight constraints:
- `weight: 686000.0` N ≈ 70,000 kg (base aircraft weight)
- `max_weight_kg: 35000.0` (maximum allowed weight)

**This made every design infeasible from the start** because the base weight (70,000 kg) exceeded the maximum allowed weight (35,000 kg).

### 2. **Insufficient Thrust-to-Weight Ratio**
With the original values:
- Total thrust: 24,000 N (12,000 N × 2 engines)
- Weight: 686,000 N
- T/W ratio: 0.035 (way too low to climb!)

A typical jet needs T/W > 0.25 for adequate climb performance.

### 3. **Payload Couldn't Help**
Even reducing payload to 0 couldn't fix the issue because:
- The base weight constraint violation was the primary blocker
- The thrust was still insufficient for the actual weight

## Solution Applied

Updated `data/samples/sample_input.json` with realistic CF34-10E values:

```json
{
  "engine_thrust": 62000.0,    // CF34-10E: ~62 kN per engine
  "engine_count": 2,
  "weight": 15000.0,            // 15,000 kg empty weight (regional jet)
  "min_weight_kg": 20000.0,     // Reasonable minimum
  "max_weight_kg": 80000.0,     // Realistic for regional jet
  "min_payload_kg": 0.0,        // Allow optimizer flexibility
  // ... other params
}
```

## Results After Fix

The optimizer now **converges successfully**:
- **Wing area**: 40 m² 
- **Climb time**: 99.2 s to 9000 m
- **T/W ratio**: ~0.5 (124,000 N thrust / 245,166 N weight)
- **Feasible**: ✅ True

## How to Diagnose Similar Issues

Set the debug environment variable to see detailed diagnostics:

```bash
# Windows PowerShell
$env:WING_SIZING_DEBUG="1"
python -m wing_sizing

# Linux/Mac
WING_SIZING_DEBUG=1 python -m wing_sizing
```

## Key Takeaways

1. **Check thrust-to-weight ratio first**: Should be > 0.25 for jets
2. **Ensure weight constraints are consistent**: base_weight + payload + structure must fit within min/max bounds
3. **Use realistic engine data**: CF34-10E is ~62 kN, not 12 kN
4. **Allow min_payload_kg = 0** to give optimizer maximum flexibility
5. **Watch units**: `weight` in JSON is interpreted as kg if < 200,000, otherwise as Newtons

## Recommended Input Validation

The optimizer should validate:
- [ ] T/W ratio > 0.2 (minimum for climb capability)
- [ ] base_mass_kg + min_payload_kg + min_wing_struct < max_weight_kg
- [ ] Engine thrust is realistic for the aircraft class

