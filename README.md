# FantasyLab

**An Explainable Decision-Support System for Fantasy Football Optimisation**

FantasyLab helps Fantasy Premier League (FPL) managers make squad and transfer
decisions. It predicts player points with an uncertainty estimate, then uses
integer linear programming to build the best squad under official FPL rules
(budget, squad structure, max 3 players per club, transfer limits).

Managers can **lock** players into the squad or **exclude** them. FantasyLab
re-optimises around those choices and reports the expected-points difference
against the unrestricted optimum, so the cost of a preference is visible.

> Academic project for 6CS007 Project and Professionalism, Herald College Kathmandu.
> Student: Aaditya Acharya (2510333) | Supervisor: Kaushal Kishor Mishra

## Features

- Historical FPL data ingestion and cleaning
- Player points prediction with uncertainty
- Squad and transfer optimisation (PuLP)
- Player lock / exclusion with opportunity-cost analysis
- Natural-language explanations of recommendations
- Back-testing against baseline strategies

## Tech stack

Python, Pandas, Scikit-Learn, PuLP, PostgreSQL, FastAPI, React

## Status

In development. See the project board and milestones for progress.
