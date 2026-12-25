# Core and analysis modules

Status: accepted on 2026-12-25. What is not decided yet is listed [at the end](#not-decided-yet).

## Context

Sample Hub tracks samples and stores their files. Later it also analyses the data: band fits with SeeBand, phases and density from XRD, thermal conductivity and zT in Thermal. These tools change for different reasons than the tracking does, and they need each other's results.

## Decision

Sample Hub is one application with a small core. Analysis tools are modules: versioned Python and npm packages, connected when the application is built.

```mermaid
flowchart TB
    subgraph core["Core: stores data and checks access"]
        direction TB
        samples["Samples, pieces, steps"]
        files["Original files"]
        results["Results"]
        access["Access rights"]
    end

    subgraph modules["Modules: take data with units, calculate, return a result"]
        direction TB
        seeband["SeeBand<br/>band fits"]
        xrd["XRD<br/>phases, density"]
        thermal["Thermal<br/>κ and zT"]
    end

    core -- "inputs" --> modules
    modules -- "results" --> core
```

|                      | Core                                                               | Module                                                                                     |
| -------------------- | ------------------------------------------------------------------ | ------------------------------------------------------------------------------------------ |
| **Owns**             | Samples, pieces, steps, files, access rights and results           | File readers, formulas and fits of one method                                              |
| **Does**             | Checks access, loads the inputs, runs the module, saves the result | Declares which data it accepts, calculates, returns a result                               |
| **In the web app**   | All screens for samples and progress                               | May bring its own panel, which gets its data through the API                               |
| **Knows nothing of** | Band models, diffraction                                           | The code of the application, the database, the file store, access rights and other modules |

- **The core does not import modules.** Only the entry points of the API and of the web app do, and they connect the modules to the core.
- **Modules never import or call each other.** Linters check both rules by the [names of the packages](../../packages/README.md), for imports between Python modules from the first module on.
- **Long calculations run in a separate process**, so that they do not block the API.
- **A separate service is an exception**, for a module with heavy or conflicting dependencies.

## How modules exchange results

One module reads what another has calculated only as a result stored by the core. For example, Thermal needs the electronic thermal conductivity from SeeBand and the density from XRD:

1. The core gives SeeBand the measured data. SeeBand returns the electronic thermal conductivity, and the core stores it.
2. The core gives XRD the diffraction pattern. XRD returns the density, and the core stores it.
3. The core gives Thermal both stored results together with the thermal measurement. Thermal does not know which module they came from.
4. Thermal returns its result, and the core stores it with links to all three inputs.

Every result keeps the version of its module, the parameters and links to its inputs. A new calculation adds a result and never overwrites an old one. This makes it possible to trace a value back to the original files and to recognise a result whose inputs have changed.

## Reasons

- One group uses Sample Hub, so one application to deploy and one database are enough.
- A module can be tested without the application, and a method can change without touching the tracking of samples.
- `seeband_core` from seeband-web is already such a package: it does not depend on a web framework or a database.

## Rejected options

| Option                     | Why not now                                                                                                      |
| -------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| Plugins loaded at run time | Useful when other groups write and install modules. Needs a stable public API and isolation of third-party code. |
| A service for each module  | Adds network calls, API versions and deployments that one group does not need.                                   |

A module registry and an SDK are also not built now.

## Cost

- Adding or updating a module needs a new build and deployment.
- All Python modules share one environment, so their dependencies must fit together. If they cannot, the exception for a separate service applies.

## Not decided yet

- **The exact contract of a module.** It will be derived from two real modules, SeeBand and Thermal, not designed in advance.
- **Which stored result a module gets** when there are several, for example from different pieces or parameters.
- **How a separate process is started and stopped:** [#148](https://github.com/pdasya/sample-hub/issues/148).
- **How outdated results are marked:** [#149](https://github.com/pdasya/sample-hub/issues/149).
