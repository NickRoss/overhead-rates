.PHONY: help schools build test serve clean

help:
	@echo "Indirect Cost Rates"
	@echo "  make schools  - data/schools.csv from IPEDS HD2024 (326 R1/R2)"
	@echo "  make build    - build webapp/out/index.html"
	@echo "  make test     - build, then run webapp/qa.js"
	@echo "  make serve    - build and preview at http://localhost:8000"
	@echo "  (deploy: push to main; GitHub Actions runs wrangler deploy)"
	@echo "  Work is tracked in beads: bd ready"

schools:
	python3 -I scripts/fetch_schools.py

build:
	node webapp/build.js

test: build
	node webapp/qa.js

serve: build
	cd webapp/out && python3 -m http.server 8000

clean:
	rm -rf webapp/out
