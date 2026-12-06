param([string]$OutputDirectory = (Join-Path $PSScriptRoot 'data'))
$ErrorActionPreference = 'Stop'
New-Item -ItemType Directory -Force -Path $OutputDirectory | Out-Null
# Units: N, mm, MPa. Explicit design assumptions are described in content.tex.
$F = 4200.0; $plateWidth = 340.0; $s1 = 9.0; $s2 = 19.0
$L1 = 82.0; $L2 = 62.0; $B = 52.0; $E = 210000.0
$fy = 355.0; $fu = 600.0; $endurance = 180.0
$start = $L1 - $B; $tip = $start + $L2; $center = $start + $B / 2
$W = $plateWidth * $s1 * $s1 / 6
$rootStress = $F * $tip / $W
$rootGoodman = 1 / ($rootStress / 2 / $endurance + $rootStress / 2 / $fu)
$rootWidthStatic = 6 * $F * $tip * 1.5 / ($fy * $s1 * $s1)
$rootWidthFatigue = 6 * $F * $tip / ($s1 * $s1) * 1.5 / 2 * (1 / $endurance + 1 / $fu)
$netWidthMinimum = 4 * 9 + 6 * $F * ($tip - 42) / ($s1 * $s1) * 1.5 * (1 / $endurance + 1 / $fu)
$netStress = 6 * $F * ($tip - 42) / (($plateWidth - 4 * 9) * $s1 * $s1)
$netGoodman = 1 / ($netStress / $endurance + $netStress / $fu)
$sumX2 = 8 * 14 * 14
$rowLow = $F / 8 - $F * ($tip - $center) * 14 / $sumX2
$rowHigh = $F / 8 + $F * ($tip - $center) * 14 / $sumX2
$envelopeQ = 1.5 * $rowHigh
$separatingQ = 1.5 * [Math]::Abs($rowLow)
$Q = $separatingQ
$localStripStress = 6 * $separatingQ * 28 / (($plateWidth/4) * $s1 * $s1)
$combinedPlateStress = 2 * ($netStress + $localStripStress)
$combinedPlateGoodman = 1 / ($combinedPlateStress / 2 / $endurance + $combinedPlateStress / 2 / $fu)
$As = 36.6; $preload = 9000.0; $C = 0.30
$boltMax = 1.2 * $preload + $C * $Q
$boltRange = $C * $Q / $As
$tanPitch = 1.25 / ([Math]::PI * 7.188)
$threadFriction = 0.14 / [Math]::Cos([Math]::PI / 6)
$threadMoment = (1.2*$preload)*7.188/2*($tanPitch+$threadFriction)/(1-$tanPitch*$threadFriction)
$boltTorsion = 16*$threadMoment/([Math]::PI*[Math]::Pow(6.466,3))
$boltEquivalent = [Math]::Sqrt([Math]::Pow($boltMax/$As,2)+3*$boltTorsion*$boltTorsion)
$boltRemainingClamp = 0.8 * $preload - (1 - $C) * $Q
$boltStiffness = $E * $As / 36
$clampStiffness = $E * [Math]::PI * (16 * 16 - 9 * 9) / 4 / 28
$weldLength = 2 * $plateWidth
$weldCenter = $center
$weldJ = 2 * $plateWidth * [Math]::Pow($B/2, 2)
$weldMoment = $F * ($tip - $weldCenter)
$weldStressStart = ($F / $weldLength + $weldMoment * ($start - $weldCenter) / $weldJ) / 4.2
$weldStressEnd = ($F / $weldLength + $weldMoment * ($L1 - $weldCenter) / $weldJ) / 4.2
$adhAverage = $F / ($plateWidth * $B)
$adhMomentTerm = 6 * $F * ($tip - $center) / ($plateWidth * $B * $B)
$adhTensionDown = $adhMomentTerm - $adhAverage
$rivetArea = [Math]::PI * 8 * 8 / 4
$rivetStress = $Q / $rivetArea
$rivetGoodman = 1 / ($rivetStress / 100 + $rivetStress / 410)
$results = [ordered]@{
  assumptions = [ordered]@{ cycle = '0..4200 N'; cycles = 2000000; width_mm = $plateWidth; fatigue_safety = 1.5; gamma_Mf = 1.35 }
  geometry = [ordered]@{ overlap_start_mm = $start; force_x_mm = $tip; group_center_mm = $center; W1_mm3 = $W }
  plate = [ordered]@{ root_stress_MPa = $rootStress; root_yield_safety = $fy/$rootStress; root_Goodman_safety = $rootGoodman; minimum_width_static_mm = $rootWidthStatic; minimum_width_root_fatigue_mm = $rootWidthFatigue; minimum_width_net_fatigue_mm = $netWidthMinimum; net_stress_MPa = $netStress; net_Goodman_safety = $netGoodman; actual_separating_force_with_prying_N = $separatingQ; local_strip_stress_MPa = $localStripStress; combined_local_peak_MPa = $combinedPlateStress; combined_Goodman_safety = $combinedPlateGoodman; upper_free_stress_MPa = 6*$F*10/($plateWidth*$s2*$s2) }
  bolts = [ordered]@{ row_signed_N = @($rowLow,$rowHigh); sum_x2_mm2 = $sumX2; external_with_prying_N = $Q; preload_N = $preload; max_force_N = $boltMax; max_stress_MPa = $boltMax/$As; thread_torsion_Nmm = $threadMoment; torsion_stress_MPa = $boltTorsion; combined_equivalent_MPa = $boltEquivalent; combined_yield_safety = 640/$boltEquivalent; stress_range_MPa = $boltRange; design_range_MPa = 1.35*$boltRange; FAT50_utilization = 1.35*$boltRange/50; remaining_clamp_N = $boltRemainingClamp; stiffness_fraction_estimate = $boltStiffness/($boltStiffness+$clampStiffness); washer_bearing_MPa = $boltMax/([Math]::PI*(24*24-9*9)/4); punching_stress_MPa = $boltMax/([Math]::PI*24*9); assumed_lateral_shear_MPa = ($F/8)/([Math]::PI*8*8/4); conservative_envelope_Q_N = $envelopeQ; conservative_envelope_range_MPa = $C*$envelopeQ/$As }
  weld = [ordered]@{ length_mm = $weldLength; center_x_mm = $weldCenter; line_inertia_mm3 = $weldJ; moment_Nmm = $weldMoment; throat_stress_endpoints_MPa = @($weldStressStart,$weldStressEnd); conservative_static_equivalent_MPa = [Math]::Sqrt(2)*$weldStressEnd; plate_stress_at_transverse_weld_MPa = 6*$F*($tip-$start)/($plateWidth*81); conditional_FAT36_utilization = 1.35*6*$F*($tip-$start)/($plateWidth*81)/36 }
  rivets = [ordered]@{ tensile_stress_MPa = $rivetStress; yield_safety = 245/$rivetStress; Goodman_safety_K2 = $rivetGoodman; head_bearing_MPa = $Q/([Math]::PI*(14*14-8.2*8.2)/4); head_shear_MPa = $Q/([Math]::PI*8*5); Goodman_required_diameter_mm = [Math]::Sqrt(4*$Q*1.5*(1/100+1/410)/[Math]::PI) }
  adhesive = [ordered]@{ area_mm2 = $plateWidth*$B; average_compression_MPa = $adhAverage; downwards_tensile_positive_endpoints_MPa = @(($adhMomentTerm-$adhAverage),(-$adhAverage-$adhMomentTerm)); downwards_tensile_peak_K3_MPa = 3*$adhTensionDown; required_static_normal_strength_K3_MPa = 1.5*3*$adhTensionDown; required_fatigue_range_K3_MPa = 1.35*3*$adhTensionDown }
  thermal = [ordered]@{ alpha_per_K = 0.000012; reference_delta_K = 80; lower_free_extension_mm = .000012*80*$L1; upper_free_extension_mm = .000012*80*$L2; overlap_common_extension_mm = .000012*80*$B; fully_restrained_stress_MPa = $E*.000012*80 }
}
# Equilibrium and limiting-state checks used in the report.
if ([Math]::Abs(4*$rowLow + 4*$rowHigh - $F) -gt 1e-8) { throw 'Force equilibrium failed' }
if ([Math]::Abs(4*(-14)*$rowLow + 4*14*$rowHigh - $F*36) -gt 1e-8) { throw 'Moment equilibrium failed' }
if ($combinedPlateGoodman -lt 1.5 -or $netGoodman -lt 1.5 -or $rootGoodman -lt 1.5) { throw 'Chosen plate width fails fatigue assumptions' }
if ($boltRemainingClamp -le 0 -or $boltEquivalent -gt 640/1.5 -or 1.35*$boltRange -gt 50) { throw 'Bolted joint verification failed' }
$json = $results | ConvertTo-Json -Depth 8
[System.IO.File]::WriteAllText((Join-Path $OutputDirectory 'results.json'), $json, (New-Object System.Text.UTF8Encoding($false)))
$results
