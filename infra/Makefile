BUILD_DIR := $(CURDIR)/.build

.PHONY: build-layer init plan apply fmt setup-init setup-apply

build-layer:
	rm -rf $(BUILD_DIR)/layer
	mkdir -p $(BUILD_DIR)/layer/python
	uv pip install \
		aws-lambda-powertools \
		beautifulsoup4 \
		httpx \
		line-bot-sdk \
		--target $(BUILD_DIR)/layer/python \
		--python-version 3.13 \
		--only-binary :all: \
		--python-platform x86_64-manylinux2014 \
		--quiet
	cd $(BUILD_DIR)/layer && zip -r ../layer.zip python -q

init: build-layer
	cd envs && terraform init

plan: build-layer
	cd envs && terraform plan

apply: build-layer
	cd envs && terraform apply -auto-approve

fmt:
	terraform fmt -recursive .

setup-init:
	cd setup && terraform init

setup-apply:
	cd setup && terraform apply
