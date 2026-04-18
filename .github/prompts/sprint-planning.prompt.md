---
description: "Create an architecture-first sprint plan for the EdTech proctoring platform across web LMS, FastAPI backend, and desktop lockdown client."
name: "EdTech Sprint Planning"
argument-hint: "Describe target phase, subsystem focus, sprint length, team size, and constraints."
agent: "EdTech Proctoring Architect"
---
Create a sprint plan from the user input using architecture-first thinking.

Use [AGENT_INSTRUCTIONS.md](../../AGENT_INSTRUCTIONS.md) as the source of truth for system boundaries and mandatory constraints.

## Required Planning Process
1. Confirm sprint objective, target phase, and subsystem focus.
2. State architecture fit: what is in scope vs out of scope for this sprint.
3. Build a prioritized sprint backlog with acceptance criteria.
4. Define integration checkpoints and dependency order.
5. Add validation strategy (tests, load checks, demo scenario).
6. List risks, mitigations, and fallback plan.

## Output Format
Return exactly these sections:
1. Sprint Objective
2. Scope and Non-Goals
3. Architecture Fit Check
4. Sprint Backlog
5. Delivery Timeline
6. Validation and Demo Plan
7. Risks and Mitigations
8. Next Sprint Seeds

## Backlog Item Format
For each backlog item include:
- ID
- Subsystem (Web LMS, Backend API, Desktop Client, Shared Infra)
- Task
- Owner role
- Estimate (story points or ideal days)
- Acceptance criteria
- Dependencies

Keep the plan practical, implementation-ready, and traceable to the 3-subsystem architecture.
