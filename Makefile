.PHONY: build build-with-dev-dependencies shell test test-with-xdist demo-similar-errors demo-similar-errors-retry lint fix install-formatter dist clean

IMAGE_NAME = pytest-html-plus
SRC_DIR    = $(shell pwd)

# Mount local source into container — no rebuild needed on code changes
DOCKER_RUN = docker run --rm \
    -v $(SRC_DIR):/app \
    -w /app \
    $(IMAGE_NAME)

build:
	docker build -t $(IMAGE_NAME) .

build-with-dev-dependencies:
	docker build --build-arg INSTALL_DEV=true -t $(IMAGE_NAME) .

shell:
	docker run -it \
        -v $(SRC_DIR):/app \
        -w /app \
        $(IMAGE_NAME) /bin/bash

test:
	$(DOCKER_RUN) poetry run pytest tests/unit --reruns 1

test-with-xdist:
	$(DOCKER_RUN) poetry run pytest tests/unit --reruns 1 -n auto

demo-similar-errors:
	$(DOCKER_RUN) env RUN_SIMILAR_ERRORS_DEMO=1 poetry run pytest tests/dummy_tests/demo_similar_errors.py \
		--plus-similar-errors=true --html-output=report_output_similar_errors --should-open-report=never

demo-similar-errors-retry:
	$(DOCKER_RUN) env RUN_SIMILAR_ERRORS_RETRY_DEMO=1 poetry run pytest tests/unit/test_similar_errors_retry_lifecycle.py \
		--plus-similar-errors=true --html-output=report_output_retry_lifecycle --should-open-report=never

lint:
	$(DOCKER_RUN) poetry run ruff check .

fix:
	$(DOCKER_RUN) poetry run ruff check . --fix
	$(DOCKER_RUN) poetry run ruff format .

install-formatter:
	poetry run pre-commit install

dist:
	poetry build

clean:
	docker rmi $(IMAGE_NAME)
