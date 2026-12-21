# core.agents (Gate 3)

Tracer kinematics, sensing, and diffusion. Agents are Lagrangian tracers:
`x += u*dt + sqrt(2*D*dt)*N(0,1)` using the partitioned `agents` RNG stream.
Empty at Gate 1; implementation lands at Gate 3.

Must never: import display, network, or game code; share an RNG stream with
another subsystem.
