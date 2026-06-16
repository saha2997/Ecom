# ADR 0001: Monorepo vs. Polyrepo Structure

## Status
Approved

## Context
The AI Commerce Platform is a highly distributed system comprising 11 microservices, infrastructure configuration (Terraform, Kubernetes Helm charts), and shared utilities. Managing these in separate repositories (polyrepo) would introduce high overhead for cross-service changes, dependencies, local development coordination, CI/CD configuration duplication, and code sharing (such as shared models and event contracts).

## Decision
We will use a **Monorepo** structure for the AI Commerce Platform.
- All 11 microservices will reside in a single repository under the `services/` directory.
- Shared domain events, models, and utility libraries will reside under the `libs/` directory.
- Infrastructure-as-Code (Terraform, Docker, Kubernetes) and CI/CD pipelines will be co-located in the same repository.

## Consequences
### Positive
- **Simplified Dependency Management**: Shared event schemas (`libs/shared-core`) can be versioned and referenced directly by all services, preventing out-of-sync message schemas.
- **Unified Local Development**: Developers can launch the entire ecosystem using a single Docker Compose or Makefile commands.
- **Streamlined CI/CD**: Standardized deployment flows can be shared, and changes to multiple services can be tested and merged atomically in a single pull request.
- **Consistent Code Quality**: Shared linting, formatting, and security scans can be configured globally.

### Negative
- **Larger Repository Size**: Git checkout and clone times might increase over time. We will mitigate this using sparse checkout configurations where applicable.
- **CI/CD Build Times**: Changes to one service could trigger builds for all services unless paths are filtered. We will configure GitHub Actions to use path-based triggers (e.g., `on.push.paths`).
- **Access Control**: Any developer has read access to the entire codebase. This is acceptable for our enterprise setup, but if strict isolation is needed later, we can split out specific services.
