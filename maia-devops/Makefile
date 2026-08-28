# metadata
ORG := lfs
APP := maia

# work dir
WORKDIR := $(shell pwd)
INFRA_DIR ?= ${WORKDIR}/environments/$(RESOURCES_DIR)

# AWS - defaults
REGION := us-east-1

# Terraform
TF_FMT_CHECK_ONLY := -check

C_TASKS := init plan validate apply destroy buildspec

.PHONY: $(C_TASKS) help
DEFAULT: help


## Terraform automation tasks
init: # Initialize Terraform configuration
	${INFO} "Init Terraform configuration for ${RESOURCES_DIR}"
	@terraform -chdir=$(INFRA_DIR) init \
		-upgrade

plan: # Create a Terraform plan
	${INFO} "Create a Terraform plan for ${RESOURCES_DIR}"
	@terraform -chdir=$(INFRA_DIR) refresh >/dev/null
	@terraform -chdir=$(INFRA_DIR) plan \
		-refresh=false \
		-out=$(INFRA_DIR)/terraform.tfplan

validate: # Validate Terraform configuration files
	${INFO} "Validate Terraform configuration for ${RESOURCES_DIR}"
	@terraform -chdir=$(INFRA_DIR) init \
		-backend=false
	@terraform -chdir=$(INFRA_DIR) validate

fmt: # Format Terraform configuration files
	${INFO} "Formatting Terraform configuration for ${RESOURCES_DIR}"
	@terraform -chdir=$(INFRA_DIR) fmt $(TF_FMT_CHECK_ONLY)

apply: # Apply terraform plan
	${INFO} "Apply a Terraform plan for ${RESOURCES_DIR}"
	@terraform -chdir=$(INFRA_DIR) apply \
		$(INFRA_DIR)/terraform.tfplan

destroy: # Destroy terraform plan
	${INFO} "Destroy Terraform plan for ${RESOURCES_DIR}"
	@terraform -chdir=$(INFRA_DIR) destroy

test: # Test Terraform configuration files
	${INFO} "Checking Terraform configuration file for ${RESOURCES_DIR}"
	@make validate
	@make TF_FMT_CHECK_ONLY= fmt

## Other deployment tasks
help: # Show help for automation tasks
	@grep -E '^[a-z.A-Z_-]+:.*?# .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?# "}; {printf "\033[36m%-30s\033[0m %s\n", $$1, $$2}'

# cosmetics
YELLOW := "\e[1;33m"
NC := "\e[0m"

# shell functions
INFO := @bash -c '\
	printf $(YELLOW); \
	echo "=> $$1"; \
	printf $(NC)' VALUE

# extract terraform resources directory
# set default RESOURCES_DIR to nonprod
ifeq ($(firstword ${MAKECMDGOALS}), $(findstring $(firstword ${MAKECMDGOALS}), ${C_TASKS}))
	ifeq ($(wordlist 2, 2, ${MAKECMDGOALS}),)
		RESOURCES_DIR := nonprod
	else
		RESOURCES_DIR := $(wordlist 2, 2, $(MAKECMDGOALS))
	endif
$(eval ${RESOURCES_DIR}:;@:)
endif

# environment variables
export AWS_REGION=${REGION}
export AWS_PROFILE=$(APP)-$(RESOURCES_DIR)
export TF_PLUGIN_CACHE_DIR=${HOME}/.terraform.d/plugin-cache
