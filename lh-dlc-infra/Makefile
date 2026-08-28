ORG       := lifescan
PACKAGE   := lh-dlc-infra
TARGET_OS := linux
SHELL     := /bin/bash

PYTHON     ?= $(shell which python)

ENV         ?= nonprod
PROFILE_KEY ?= lifescan
PROFILE     ?= $(PROFILE_KEY)-$(ENV)

NAMING_CONVENTION_PREFIX ?= lh-$(ENV)

ACCOUNT_ID_nonprod := 711121657991
ACCOUNT_ID_preprod := 478596192895
ACCOUNT_ID_prod    := 557510210292
ACCOUNT_ID         ?= $(ACCOUNT_ID_$(ENV))

# If this is a "virtual environment" or "multi-tenant" deployment
# such as nonprod-test, strip everything after the environment name,
# so we are left with just the shared environment / account, such as
# "nonprod". This allows the Makefile to standardize on a naming
# convention for the profile so the same profile is used for all tenants
# / virtual environments deployed within an account.
ifneq (,$(findstring -,$(ENV)))
    PROFILE = $(PROFILE_KEY)-$(shell echo "${ENV}" | cut -f1 -d"-")
endif

REGION     ?= us-east-1
STACK      ?= default
TEMPLATE   ?= $(STACK)
PARAMETERS ?= $(ENV)/$(STACK)
TIMEOUT    ?= 25
POLICY     ?= deny-all.json

STACK_NAME = $(DATA_PRODUCT_NAME)-$(ENV)-$(STACK)
ARTIFACT_BUCKET ?= $(NAMING_CONVENTION_PREFIX)-cb-artifacts-$(ACCOUNT_ID)-$(REGION)

DATA_PRODUCT_NAME  ?= dlc

GLUE_ETL_BRANCH_nonprod      = develop
GLUE_ETL_BRANCH_nonprod_test = $(GLUE_ETL_BRANCH_nonprod)
GLUE_ETL_BRANCH_preprod      = preprod
GLUE_ETL_BRANCH_prod         = main
GLUE_ETL_BRANCH              ?= $(GLUE_ETL_BRANCH_$(ENV))
ifneq (,$(findstring -,$(ENV)))
    GLUE_ETL_BRANCH = $(GLUE_ETL_BRANCH_$(shell echo "${ENV}" | cut -f1 -d"-"))
endif

GLUE_ETL_ROOT      ?= $(shell dirname $(shell pwd))/lh-dlc-etl
GLUE_ETL_SRC       ?= $(GLUE_ETL_ROOT)/cfn
GLUE_STEPFUNC_PATH ?= $(GLUE_ETL_SRC)/templates/stepfunctions/
GLUE_JOB_PATH      ?= $(GLUE_ETL_SRC)/templates/gjobs/
GLUE_LAMBDA_PATH   ?= $(GLUE_ETL_SRC)/templates/lambda
GLUE_WORKFLOW_PATH ?= $(GLUE_ETL_SRC)/templates/gwfs
EVENTBRIDGE_PATH   ?= $(GLUE_ETL_SRC)/templates/eventbridge

GLUE_ETL_BUCKET ?= $(NAMING_CONVENTION_PREFIX)-gj-script-$(REGION)-$(ACCOUNT_ID).s3.amazonaws.com

SAFE_BRANCH_NAME=$(subst /,-,$(GLUE_ETL_BRANCH))
FEATURE_BRANCH_BUCKET ?= $(NAMING_CONVENTION_PREFIX)-gj-scripts-$(SAFE_BRANCH_NAME)-$(REGION)-$(ACCOUNT_ID)

# Text colors
RED=\033[0;31m
GREEN=\033[0;32m
YELLOW=\033[1;33m
NO_COLOR=\033[0m


default: all

.PHONY: create-stack update-stack delete-stack \
	update-stack-allow-all update-stack-with-policy \
	wait-for-stack wait-for-delete \
	create-and-wait-for-stack delete-and-wait-for-stack \
	set-policy-deny enable-termination-protection disable-termination-protection \
	all all-delete lint validate-template

env:
	@echo "ACCOUNT_ID: $(ACCOUNT_ID)"
	@echo "ENV: $(ENV)"
	@echo "PROFILE: $(PROFILE)"
	@echo "REGION: $(REGION)"
	@echo "NAMING_CONVENTION_PREFIX: $(NAMING_CONVENTION_PREFIX)"
	@echo "STACK_NAME: $(STACK_NAME)"
	@echo "PARAMETERS: $(PARAMETERS)"
	@echo "TIMEOUT: $(TIMEOUT)"
	@echo "POLICY: $(POLICY)"
	@echo "ARTIFACT_BUCKET: $(ARTIFACT_BUCKET)"
	@echo "DATA_PRODUCT_NAME: $(DATA_PRODUCT_NAME)"
	@echo "GLUE_ETL_BRANCH: $(GLUE_ETL_BRANCH)"
	@echo "GLUE_ETL_ROOT: $(GLUE_ETL_ROOT)"
	@echo "GLUE_ETL_SRC: $(GLUE_ETL_SRC)"
	@echo "GLUE_JOB_PATH: $(GLUE_JOB_PATH)"
	@echo "GLUE_LAMBDA_PATH: $(GLUE_LAMBDA_PATH)"
	@echo "GLUE_WORKFLOW_PATH: $(GLUE_WORKFLOW_PATH)"
	@echo "GLUE_STEPFUNC_PATH: $(GLUE_STEPFUNC_PATH)"
	@echo "GLUE_ETL_BUCKET: $(GLUE_ETL_BUCKET)"
	@echo "FEATURE_BRANCH_BUCKET: $(FEATURE_BRANCH_BUCKET)"

create-stack:
	aws cloudformation create-stack \
		--stack-name $(STACK_NAME) \
		--template-body file://cloudformation/templates/$(TEMPLATE).template \
		--parameters file://cloudformation/parameters/$(PARAMETERS).parameters \
		--capabilities CAPABILITY_NAMED_IAM \
		--region $(REGION) \
		--profile $(PROFILE) \
		--disable-rollback \
		--timeout-in-minutes $(TIMEOUT)

update-stack:
	aws cloudformation update-stack \
		--stack-name $(STACK_NAME) \
		--template-body file://cloudformation/templates/$(TEMPLATE).template \
		--parameters file://cloudformation/parameters/$(PARAMETERS).parameters \
		--capabilities CAPABILITY_NAMED_IAM \
		--region $(REGION) \
		--profile $(PROFILE)

update-stack-allow-all:
	aws cloudformation update-stack \
		--stack-name $(STACK_NAME) \
		--template-body file://cloudformation/templates/$(TEMPLATE).template \
		--parameters file://cloudformation/parameters/$(PARAMETERS).parameters \
		--stack-policy-during-update-body file://cloudformation/policies/allow-all.json \
		--capabilities CAPABILITY_NAMED_IAM \
		--region $(REGION) \
		--profile $(PROFILE)

update-stack-with-policy:
	aws cloudformation update-stack \
		--stack-name $(STACK) \
		--template-body file://cloudformation/templates/$(TEMPLATE).template \
		--parameters file://cloudformation/parameters/$(PARAMETERS).parameters \
		--stack-policy-during-update-body file://cloudformation/policies/$(POLICY).json \
		--capabilities CAPABILITY_NAMED_IAM \
		--region $(REGION) \
		--profile $(PROFILE)

delete-stack:
	aws cloudformation delete-stack \
		--stack-name $(STACK_NAME) \
		--region $(REGION) \
		--profile $(PROFILE)

deploy-stack:
	aws s3 cp \
		cloudformation/$(STACK_NAME).template s3://$(ARTIFACT_BUCKET)/$(TEMPLATE).template \
		--region "${REGION}" \
		--profile "${PROFILE}"

wait-for-create:
	aws cloudformation wait stack-create-complete \
		--stack-name $(STACK_NAME) \
		--region $(REGION) \
		--profile $(PROFILE)

wait-for-delete:
	aws cloudformation wait stack-delete-complete \
		--stack-name $(STACK_NAME) \
		--region $(REGION) \
		--profile $(PROFILE)

create-and-wait-for-stack:
	@echo -e "${GREEN}Creating stack: $(STACK_NAME)${NO_COLOR}"
	ENV=$(ENV) PROFILE=$(PROFILE) STACK=$(STACK) $(MAKE) create-stack wait-for-create
	@echo -e "${GREEN}Successfully created stack: $(STACK)${NO_COLOR}\n"

delete-and-wait-for-stack:
	@echo -e "${GREEN}Deleting stack: $(STACK_NAME)${NO_COLOR}"
	ENV=$(ENV) PROFILE=$(PROFILE) STACK=$(STACK) $(MAKE) delete-stack wait-for-delete
	@echo -e "${GREEN}Successfully deleted stack: $(STACK)${NO_COLOR}\n"

set-policy-deny:
	 aws cloudformation set-stack-policy \
	   --stack-name $(STACK_NAME) \
	   --stack-policy-body file://cloudformation/policies/deny-all.json \
	   --region "${REGION}" \
	   --profile "${PROFILE}"

enable-termination-protection:
	aws cloudformation update-termination-protection \
    	--stack-name $(STACK_NAME) \
    	--enable-termination-protection \
		--region "${REGION}" \
	    --profile "${PROFILE}"

disable-termination-protection:
	aws cloudformation update-termination-protection \
    	--stack-name $(STACK_NAME) \
    	--no-enable-termination-protection \
		--region "${REGION}" \
	    --profile "${PROFILE}"

lint:
	FILES="cloudformation/templates/*" ; \
	for f in $$FILES ; do \
		echo "Validating template: $$f" ; \
		THIS_STACK_NAME=`basename -s .template "$$f"` ; \
		echo "Stack name: $(ENV)-$$THIS_STACK_NAME" ; \
		aws cloudformation validate-template \
			--template-body "file://cloudformation/templates/$$THIS_STACK_NAME.template" \
			--profile $(PROFILE) ; \
	done

validate-template:
	aws cloudformation validate-template \
		--template-body file://cloudformation/templates/$(STACK).template \
		--profile $(PROFILE)


create-glue-jobs:
	FILES="$(GLUE_ETL_SRC)/templates/gjobs/*" ; \
	for f in $$FILES ; do \
		THIS_STACK_NAME=`basename -s .json "$$f"` ; \
		echo -e "${GREEN}Creating Glue job: $$THIS_STACK_NAME${NO_COLOR}" ; \
		aws cloudformation create-stack \
			--stack-name $(DATA_PRODUCT_NAME)-$(ENV)-$$THIS_STACK_NAME \
			--template-url https://$(GLUE_ETL_BUCKET)/dlcApp/cfn/templates/gjobs/$$THIS_STACK_NAME.json \
			--parameters ParameterKey=Environment,ParameterValue=$(ENV) \
			--capabilities CAPABILITY_NAMED_IAM \
			--region $(REGION) \
			--profile $(PROFILE) \
			--disable-rollback \
			--timeout-in-minutes 25 ; \
	done

update-glue-jobs:
	FILES="$(GLUE_JOB_PATH)/*" ; \
	for f in $$FILES ; do \
		THIS_STACK_NAME=`basename -s .json "$$f"` ; \
		echo -e "${GREEN}Updating Glue job: $$THIS_STACK_NAME.json${NO_COLOR}" ; \
		aws cloudformation update-stack \
			--stack-name $(DATA_PRODUCT_NAME)-$(ENV)-$$THIS_STACK_NAME \
			--template-url https://$(GLUE_ETL_BUCKET)/dlcApp/cfn/templates/gjobs/$$THIS_STACK_NAME.json \
			--parameters ParameterKey=Environment,ParameterValue=$(ENV) \
			--capabilities CAPABILITY_NAMED_IAM \
			--region $(REGION) \
			--profile $(PROFILE) \
			--disable-rollback ; \
	done

delete-glue-jobs:
	FILES="$(GLUE_JOB_PATH)/*" ; \
	for f in $$FILES ; do \
		THIS_STACK_NAME=`basename -s .json "$$f"` ; \
		echo -e "${GREEN}Deleting Glue job: $$THIS_STACK_NAME${NO_COLOR}" ; \
		aws cloudformation delete-stack \
			--stack-name $(DATA_PRODUCT_NAME)-$(ENV)-$$THIS_STACK_NAME \
			--region $(REGION) \
			--profile $(PROFILE) ; \
	done

create-stepfunctions:
	FILES="$(GLUE_STEPFUNC_PATH)/*" ; \
	for f in $$FILES ; do \
		THIS_STACK_NAME=`basename -s .yaml "$$f"` ; \
		echo -e "${GREEN}Creating step function: $$THIS_STACK_NAME${NO_COLOR}" ; \
		aws cloudformation create-stack \
			--stack-name $(DATA_PRODUCT_NAME)-$(ENV)-$$THIS_STACK_NAME \
			--template-url https://$(GLUE_ETL_BUCKET)/dlcApp/cfn/templates/stepfunctions/$$THIS_STACK_NAME.yaml \
			--parameters ParameterKey=Environment,ParameterValue=$(ENV) \
			--capabilities CAPABILITY_NAMED_IAM \
			--region $(REGION) \
			--profile $(PROFILE) \
			--disable-rollback \
			--timeout-in-minutes 25 ; \
	done

update-stepfunctions:
	FILES="$(GLUE_STEPFUNC_PATH)/*" ; \
	for f in $$FILES ; do \
		THIS_STACK_NAME=`basename -s .yaml "$$f"` ; \
		echo -e "${GREEN}Updating step function: $$THIS_STACK_NAME${NO_COLOR}" ; \
		aws cloudformation update-stack \
			--stack-name $(DATA_PRODUCT_NAME)-$(ENV)-$$THIS_STACK_NAME \
			--template-url https://$(GLUE_ETL_BUCKET)/dlcApp/cfn/templates/stepfunctions/$$THIS_STACK_NAME.yaml \
			--parameters ParameterKey=Environment,ParameterValue=$(ENV) \
			--capabilities CAPABILITY_NAMED_IAM \
			--region $(REGION) \
			--profile $(PROFILE) \
			--disable-rollback ; \
	done

delete-stepfunctions:
	FILES="$(GLUE_STEPFUNC_PATH)/*" ; \
	for f in $$FILES ; do \
		THIS_STACK_NAME=`basename -s .yaml "$$f"` ; \
		echo -e "${GREEN}Deleting step function: $$THIS_STACK_NAME${NO_COLOR}" ; \
		aws cloudformation delete-stack \
			--stack-name $(DATA_PRODUCT_NAME)-$(ENV)-$$THIS_STACK_NAME \
			--region $(REGION) \
			--profile $(PROFILE) ; \
	done

create-lambdas:
	FILES="$(GLUE_LAMBDA_PATH)/*" ; \
	for f in $$FILES ; do \
		THIS_STACK_NAME=`basename -s .yaml "$$f"` ; \
		echo -e "${GREEN}Creating lambda: $$THIS_STACK_NAME${NO_COLOR}" ; \
		aws cloudformation create-stack \
			--stack-name $(DATA_PRODUCT_NAME)-$(ENV)-$$THIS_STACK_NAME \
			--template-url https://$(GLUE_ETL_BUCKET)/dlcApp/cfn/templates/lambda/$$THIS_STACK_NAME.yaml \
			--parameters ParameterKey=Environment,ParameterValue=$(ENV) \
			--capabilities CAPABILITY_NAMED_IAM \
			--region $(REGION) \
			--profile $(PROFILE) \
			--disable-rollback \
			--timeout-in-minutes 25 ; \
	done

update-lambdas:
	FILES="$(GLUE_LAMBDA_PATH)/*" ; \
	for f in $$FILES ; do \
		THIS_STACK_NAME=`basename -s .yaml "$$f"` ; \
		echo -e "${GREEN}Updating lambda: $$THIS_STACK_NAME${NO_COLOR}" ; \
		aws cloudformation update-stack \
			--stack-name $(DATA_PRODUCT_NAME)-$(ENV)-$$THIS_STACK_NAME \
			--template-url https://$(GLUE_ETL_BUCKET)/dlcApp/cfn/templates/lambda/$$THIS_STACK_NAME.yaml \
			--parameters ParameterKey=Environment,ParameterValue=$(ENV) \
			--capabilities CAPABILITY_NAMED_IAM \
			--region $(REGION) \
			--profile $(PROFILE) \
			--disable-rollback ; \
	done

delete-lambdas:
	FILES="$(GLUE_LAMBDA_PATH)/*" ; \
	for f in $$FILES ; do \
		THIS_STACK_NAME=`basename -s .yaml "$$f"` ; \
		echo -e "${GREEN}Deleting lambda: $$THIS_STACK_NAME${NO_COLOR}" ; \
		aws cloudformation delete-stack \
			--stack-name $(DATA_PRODUCT_NAME)-$(ENV)-$$THIS_STACK_NAME \
			--region $(REGION) \
			--profile $(PROFILE) ; \
	done

create-workflows:
	FILES="$(GLUE_WORKFLOW_PATH)/*" ; \
	for f in $$FILES ; do \
		THIS_STACK_NAME=`basename -s .json "$$f"` ; \
		echo -e "${GREEN}Creating workflow: $$THIS_STACK_NAME${NO_COLOR}" ; \
		aws cloudformation create-stack \
			--stack-name $(DATA_PRODUCT_NAME)-$(ENV)-$$THIS_STACK_NAME \
			--template-url https://$(GLUE_ETL_BUCKET)/dlcApp/cfn/templates/gwfs/$$THIS_STACK_NAME.json \
			--parameters ParameterKey=Environment,ParameterValue=$(ENV) \
			--capabilities CAPABILITY_NAMED_IAM \
			--region $(REGION) \
			--profile $(PROFILE) \
			--disable-rollback \
			--timeout-in-minutes 25 ; \
	done

update-workflows:
	FILES="$(GLUE_WORKFLOW_PATH)/*" ; \
	for f in $$FILES ; do \
		THIS_STACK_NAME=`basename -s .json "$$f"` ; \
		echo -e "${GREEN}Updating workflow: $$THIS_STACK_NAME${NO_COLOR}" ; \
		aws cloudformation update-stack \
			--stack-name $(DATA_PRODUCT_NAME)-$(ENV)-$$THIS_STACK_NAME \
			--template-url https://$(GLUE_ETL_BUCKET)/dlcApp/cfn/templates/gwfs/$$THIS_STACK_NAME.json \
			--parameters ParameterKey=Environment,ParameterValue=$(ENV) \
			--capabilities CAPABILITY_NAMED_IAM \
			--region $(REGION) \
			--profile $(PROFILE) \
			--disable-rollback ; \
	done

delete-workflows:
	FILES="$(GLUE_WORKFLOW_PATH)/*" ; \
	for f in $$FILES ; do \
		THIS_STACK_NAME=`basename -s .json "$$f"` ; \
		echo -e "${GREEN}Deleting workflow: $$THIS_STACK_NAME${NO_COLOR}" ; \
		aws cloudformation delete-stack \
			--stack-name $(DATA_PRODUCT_NAME)-$(ENV)-$$THIS_STACK_NAME \
			--region $(REGION) \
			--profile $(PROFILE) ; \
	done

create-eventbridge:
	FILES="$(EVENTBRIDGE_PATH)/*" ; \
	for f in $$FILES ; do \
		THIS_STACK_NAME=`basename -s .yaml "$$f"` ; \
		echo -e "${GREEN}Creating eventbridge: $$THIS_STACK_NAME${NO_COLOR}" ; \
		aws cloudformation create-stack \
			--stack-name $(DATA_PRODUCT_NAME)-$(ENV)-$$THIS_STACK_NAME \
			--template-url https://$(GLUE_ETL_BUCKET)/dlcApp/cfn/templates/eventbridge/$$THIS_STACK_NAME.yaml \
			--parameters ParameterKey=Environment,ParameterValue=$(ENV) \
			--capabilities CAPABILITY_NAMED_IAM \
			--region $(REGION) \
			--profile $(PROFILE) \
			--disable-rollback \
			--timeout-in-minutes 25 ; \
	done

update-eventbridge:
	FILES="$(EVENTBRIDGE_PATH)/*" ; \
	for f in $$FILES ; do \
		THIS_STACK_NAME=`basename -s .yaml "$$f"` ; \
		echo -e "${GREEN}Updating eventbridge: $$THIS_STACK_NAME${NO_COLOR}" ; \
		aws cloudformation update-stack \
			--stack-name $(DATA_PRODUCT_NAME)-$(ENV)-$$THIS_STACK_NAME \
			--template-url https://$(GLUE_ETL_BUCKET)/dlcApp/cfn/templates/eventbridge/$$THIS_STACK_NAME.yaml \
			--parameters ParameterKey=Environment,ParameterValue=$(ENV) \
			--capabilities CAPABILITY_NAMED_IAM \
			--region $(REGION) \
			--profile $(PROFILE) \
			--disable-rollback ; \
	done

delete-eventbridge:
	FILES="$(EVENTBRIDGE_PATH)/*" ; \
	for f in $$FILES ; do \
		THIS_STACK_NAME=`basename -s .yaml "$$f"` ; \
		echo -e "${GREEN}Deleting eventbridge: $$THIS_STACK_NAME${NO_COLOR}" ; \
		aws cloudformation delete-stack \
			--stack-name $(DATA_PRODUCT_NAME)-$(ENV)-$$THIS_STACK_NAME \
			--region $(REGION) \
			--profile $(PROFILE) ; \
	done

redeploy-etl-with-delete:
	@echo -e "${GREEN}Starting DLC Glue and Step Functions re-deployment...${NO_COLOR}"
	cd $(GLUE_ETL_ROOT)
	-git checkout $(GLUE_ETL_BRANCH)
	-git pull
	$(MAKE) delete-stepfunctions delete-glue-jobs create-glue-jobs create-stepfunctions
	@echo -e "${GREEN}DLC Glue and Step Functions re-deployment complete${NO_COLOR}\n"

redeploy-etl: 
	@echo -e "${GREEN}Starting DLC Glue, Step Functions, Lambdas & SWF re-deployment (without delete)...${NO_COLOR}"
	cd $(GLUE_ETL_ROOT)
	-git checkout $(GLUE_ETL_BRANCH)
	-git pull
	-$(MAKE) create-eventbridge
	-$(MAKE) create-glue-jobs
	-$(MAKE) create-workflows
	-$(MAKE) create-lambdas
	-$(MAKE) create-stepfunctions
	-$(MAKE) update-eventbridge
	-$(MAKE) update-glue-jobs
	-$(MAKE) update-workflows
	-$(MAKE) update-lambdas
	-$(MAKE) update-stepfunctions
	@echo -e "${GREEN}DLC Glue and Step Functions re-deployment complete${NO_COLOR}\n"

# redeploy: 
# 	cd $(GLUE_ETL_ROOT)
# 	#delete-glue-jobs delete-step-functions create-glue-jobs create-stepfunctions

all:
	@echo -e "${GREEN}Starting DLC infrastructure deployment...${NO_COLOR}"

	STACK=glue-role $(MAKE) create-and-wait-for-stack
	STACK=glue-connection TEMPLATE=glue-connection PARAMETERS=$(ENV)/glue-connection-redshift $(MAKE) create-and-wait-for-stack
	STACK=pipeline-glue-jobs $(MAKE) create-and-wait-for-stack
	$(MAKE) create-glue-jobs
	$(MAKE) create-workflows
	$(MAKE) create-lambdas
	$(MAKE) create-stepfunctions

	@echo -e "${GREEN}DLC deployment complete${NO_COLOR}\n"

all-delete:
	@echo -e "${GREEN}Starting DLC infrastructure and application tear-down...${NO_COLOR}"

	$(MAKE) delete-glue-jobs
	$(MAKE) delete-workflows
	$(MAKE) delete-lambdas
	$(MAKE) delete-stepfunctions
	STACK=glue-connection TEMPLATE=glue-connection PARAMETERS=$(ENV)/glue-connection-redshift $(MAKE) delete-and-wait-for-stack
	STACK=glue-role $(MAKE) delete-and-wait-for-stack
	STACK=pipeline-glue-jobs $(MAKE) delete-and-wait-for-stack

	@echo -e "${GREEN}DLC application stacks successfully deleted${NO_COLOR}\n"


create-feature-branch-workflow:
	aws cloudformation create-stack \
		--stack-name $(DATA_PRODUCT_NAME)-$(ENV)-pipeline-etl-$(SAFE_BRANCH_NAME) \
		--template-body file://cloudformation/templates/pipeline-etl-feature.template \
		--parameters file://cloudformation/parameters/$(ENV)/pipeline-etl-$(SAFE_BRANCH_NAME).parameters \
		--capabilities CAPABILITY_NAMED_IAM \
		--region $(REGION) \
		--profile $(PROFILE) \
		--disable-rollback \
		--timeout-in-minutes $(TIMEOUT)

delete-feature-branch-workflow:
	-aws s3 rm s3://$(FEATURE_BRANCH_BUCKET) --recursive --region $(REGION) --profile $(PROFILE)
	-aws s3api delete-bucket --bucket $(FEATURE_BRANCH_BUCKET) --region $(REGION) --profile $(PROFILE)
	STACK=pipeline-etl-$(SAFE_BRANCH_NAME) $(MAKE) delete-stack
