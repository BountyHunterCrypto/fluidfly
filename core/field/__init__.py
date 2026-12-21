# SPDX-License-Identifier: Apache-2.0
"""Field layer: D3Q19 LBM BGK, Jacobi pressure, vorticity, Q-criterion, invariants."""
from .grid import ScalarGrid
from .invariants import (
    CFLViolation,
    DiffusionNumberViolation,
    InvariantError,
    MassDriftViolation,
    TauViolation,
    check_cfl,
    check_diffusion_number,
    check_mass_drift,
    check_tau,
    diffusion_number,
)
from .lbm import (
    CS2,
    LATTICE_VELOCITIES,
    LATTICE_WEIGHTS,
    OPPOSITE,
    LBMField,
    kinematic_viscosity_lattice,
    kinematic_viscosity_m2_s,
)

__all__ = [
    "ScalarGrid",
    "CS2",
    "LATTICE_VELOCITIES",
    "LATTICE_WEIGHTS",
    "OPPOSITE",
    "LBMField",
    "kinematic_viscosity_lattice",
    "kinematic_viscosity_m2_s",
    "InvariantError",
    "TauViolation",
    "CFLViolation",
    "DiffusionNumberViolation",
    "MassDriftViolation",
    "check_tau",
    "check_cfl",
    "diffusion_number",
    "check_diffusion_number",
    "check_mass_drift",
]
