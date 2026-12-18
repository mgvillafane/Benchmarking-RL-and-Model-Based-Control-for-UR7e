# Learned vs. model-based control on a UR7e

Website for our EECS 106A/206A final project at UC Berkeley, Fall 2026: a fair comparison of reinforcement learning (PPO, SAC, residual RL) and model-based control (PID, MPC, nonlinear MPC) for path tracking on a real UR7e arm.

**Site:** https://mgvillafane.github.io/Benchmarking-RL-and-Model-Based-Control-for-UR7e/

## What is here

| Branch | Contents |
|---|---|
| `main` | The source of the site: pages, data, videos and the build script |
| `gh-pages` | The built site that GitHub Pages serves |

| Path on `main` | Contents |
|---|---|
| `src/` | One HTML body per page, plus the stylesheet and the chart code |
| `data/` | The numbers behind the charts and tables: lab logs from Dec 3, 4 and 6, 2026, and the benchmark's result tables |
| `media/` | Videos and pictures |
| `build.py`, `tex.js`, `comm.py` | Assemble the pages, typeset the equations and draw the ROS 2 diagram |
| `tools/` | Scripts that rendered the videos and exported the logs. They need the project's simulator |

The simulator, controllers, training code and ROS 2 package are in the team's project repository: https://github.com/Ryan032174/eecs106a-fa26-final-project

## Change the site

Edit the files in `src/`, `data/` or `media/`, never the built pages. With Python 3.12 or newer and Node:

```
npm install
git worktree add ../ur7e-website gh-pages
python build.py ../ur7e-website
python -m http.server 8000 --directory ../ur7e-website
```

Check the result at http://localhost:8000, then commit on both branches and push.

## Equations that build up

In `src/p_index.html`, `\T{n}{...}` marks a term of an equation. The terms appear in the order of `n` when the equation comes into view. Text inside `<span data-for="n">` lights up with term `n`.

## The ROS 2 diagram

`comm.py` draws the nodes and connections in two layouts, wide and stacked. Paths are marked `data-e`, boxes `data-p`. The last block of `src/site.js` holds one script per phase (move, switch, track, stop, stall) and moves the messages along those paths. The joint values and compute times come from `data/comm.json`, which `tools/export_comm.py` takes from the robot logs.
