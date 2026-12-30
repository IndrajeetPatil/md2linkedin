.PHONY: update-deps upgrade-deps format lint typecheck typecoverage audit deadcode qa hooks actions-lock actions-lock-verify test-coverage mutation-test benchmark build test-package check-package build-docs serve-docs help

# ANSI color codes
RED = \033[0;31m
GREEN = \033[0;32m
YELLOW = \033[0;33m
BLUE = \033[0;34m
NC = \033[0m

# --------------------------------------
# Dependencies
# --------------------------------------

update-deps:
	uv sync --upgrade
	prek update --freeze

upgrade-deps: update-deps

# --------------------------------------
# Code Quality
# --------------------------------------

format:
	uv run ruff check --select missing-trailing-comma --fix
	uv run ruff format

lint:
	uv run ruff check --fix

typecheck:
	uv run ty check
	uv check --preview-features check-command --script hextools/sticker.py

typecoverage:
	uv run pyrefly coverage check --fail-under 100 --strict

audit:
	uv audit --no-dev --preview-features audit && uv run deptry src

deadcode:
	uv run unref check --show-transitive

qa: format lint typecheck typecoverage audit deadcode

hooks:
	prek run --all-files

actions-lock:
	bash scripts/actions-lock.sh

actions-lock-verify:
	bash scripts/actions-lock.sh --verify

# --------------------------------------
# Package Testing
# --------------------------------------

test-coverage:
	# No path argument: a path overrides ``testpaths`` and walks the whole
	# tree, which collects mutmut's copy of the suite under ``mutants/``.
	uv run coverage run -m pytest
	uv run coverage report
	uv run coverage html

# Simulation measures CPU work in CI; locally this checks correctness.
benchmark:
	PYTHONHASHSEED=0 uv run --no-sync pytest tests/benchmarks \
		--codspeed --codspeed-mode=simulation --random-order-bucket=none

mutation-test:
	rm -rf mutants/
	uv run mutmut run
	uv run mutmut results
	uv run mutmut export-cicd-stats
	@survived=$$(uv run python -c "import json, sys; sys.stdout.write(str(json.load(open('mutants/mutmut-cicd-stats.json'))['survived']))"); \
	echo "Surviving mutants: $$survived"; \
	if [ "$$survived" != "0" ]; then \
		printf "$(RED)Mutation testing failed: $$survived mutant(s) survived.$(NC)\n"; \
		exit 1; \
	fi

build:
	uv build

test-package: test-coverage

check-package: test-package qa build

# --------------------------------------
# Documentation
# --------------------------------------

build-docs:
	uv run zensical build --strict

serve-docs: build-docs
	uv run zensical serve --strict

# --------------------------------------
# Help
# --------------------------------------

help:
	@printf "$(BLUE)Usage: make [target]$(NC)\n\n"
	@printf "$(YELLOW)Available Targets:$(NC)\n"
	@printf "$(GREEN) Dependencies:$(NC)\n"
	@printf "    $(RED)update-deps$(NC)    - Update and sync dependencies\n"
	@printf "    $(RED)upgrade-deps$(NC)   - Alias for update-deps\n\n"
	@printf "$(GREEN) Code Quality:$(NC)\n"
	@printf "    $(RED)format$(NC)        - Format code using ruff\n"
	@printf "    $(RED)lint$(NC)          - Lint code with ruff and fix issues\n"
	@printf "    $(RED)typecheck$(NC)     - Run type checking with ty\n"
	@printf "    $(RED)typecoverage$(NC)  - Enforce 100%% strict type coverage with pyrefly\n"
	@printf "    $(RED)audit$(NC)         - Audit prod dependencies for vulnerabilities\n"
	@printf "    $(RED)deadcode$(NC)      - Check for dead code with unref\n"
	@printf "    $(RED)qa$(NC)            - Run all quality checks (format, lint, typecheck, typecoverage, audit, deadcode)\n"
	@printf "    $(RED)hooks$(NC)         - Run all prek pre-commit hooks\n\n"
	@printf "$(GREEN) CI Lockfile:$(NC)\n"
	@printf "    $(RED)actions-lock$(NC)        - Regenerate and verify .github/workflows/actions.lock\n"
	@printf "    $(RED)actions-lock-verify$(NC) - Verify .github/workflows/actions.lock\n\n"
	@printf "$(GREEN) Testing and Packaging:$(NC)\n"
	@printf "    $(RED)test-coverage$(NC) - Run tests and generate coverage report\n"
	@printf "    $(RED)mutation-test$(NC) - Run mutmut mutation testing on the source\n"
	@printf "    $(RED)benchmark$(NC)     - Run CodSpeed benchmarks (correctness only locally)\n"
	@printf "    $(RED)build$(NC)         - Build the package\n"
	@printf "    $(RED)test-package$(NC)  - Run tests and coverage\n"
	@printf "    $(RED)check-package$(NC) - Full package check (tests, QA, build)\n\n"
	@printf "$(GREEN) Documentation:$(NC)\n"
	@printf "    $(RED)build-docs$(NC)    - Build documentation with strict validation\n"
	@printf "    $(RED)serve-docs$(NC)    - Build and serve documentation\n\n"
	@printf "$(YELLOW)Examples:$(NC)\n"
	@printf "    make $(RED)test-coverage$(NC)  # Run tests and coverage\n"
	@printf "    make $(RED)qa$(NC)             # Run all quality checks\n"
	@printf "    make $(RED)check-package$(NC)  # Run full package validation\n"
	@printf "    make $(RED)serve-docs$(NC)     # Serve documentation locally\n"
