ORG       := lifescan
PACKAGE   := lh-gtn-infra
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

DATA_PRODUCT_NAME ?= gtn

GLUE_ETL_BRANCH_nonprod      = develop
GLUE_ETL_BRANCH_nonprod_test = $(GLUE_ETL_BRANCH_nonprod)
GLUE_ETL_BRANCH_preprod      = preprod
GLUE_ETL_BRANCH_prod         = master
GLUE_ETL_BRANCH              = $(GLUE_ETL_BRANCH_$(ENV))
ifneq (,$(findstring -,$(ENV)))
    GLUE_ETL_BRANCH = $(GLUE_ETL_BRANCH_$(shell echo "${ENV}" | cut -f1 -d"-"))
endif

GLUE_ETL_ROOT      ?= $(shell dirname $(shell pwd))/lh-gtn-etl
GLUE_ETL_SRC       ?= $(GLUE_ETL_ROOT)/cfn
GLUE_WORKFLOW_PATH ?= $(GLUE_ETL_SRC)/templates/gwfs/
GLUE_JOB_PATH      ?= $(GLUE_ETL_SRC)/templates/gjobs/

RDS_STACK_NAME              = rds-aurora-postgres
RDS_INCREMENTALS_STACK_NAME = rds-aurora-postgres-incremental

SSM_INSTANCE_ID ?=

# Text colors
RED=\033[0;31m
GREEN=\033[0;32m
YELLOW=\033[1;33m
NO_COLOR=\033[0m


.PHONY: lint clean lambdas lambda-rds-aurora-postgres lambda-rds-aurora-postgres-redeploy lambda-rds-aurora-postgres-clean \
	create-stack update-stack delete-stack deploy-stack wait-for-stack create-and-wait-for-stack \
	create-glue-jobs update-glue-jobs create-glue-workflows update-glue-workflows delete-glue-workflows \
	all all-delete delete-s3-buckets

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
	@echo "GLUE_WORKFLOW_PATH: $(GLUE_WORKFLOW_PATH)"

clean: lambda-rds-aurora-postgres-clean lambda-rds-aurora-postgres-incremental-clean

lambdas: lambda-rds-aurora-postgres lambda-rds-aurora-postgres-incremental

lambda-rds-aurora-postgres:
	cd cloudformation/lambdas/$(RDS_STACK_NAME) ; \
	$(PYTHON) -m venv venv ; \
	source venv/bin/activate ; \
	pip install boto3 ; \
	pip install cfnresponse ; \
	pip install psycopg2-binary ; \
	pip install traceback ; \
	deactivate ; \
	cd venv/lib/python*/site-packages ; \
	zip -r ../../../../$(RDS_STACK_NAME).zip .

	cd cloudformation/lambdas/$(RDS_STACK_NAME) ; \
	zip $(RDS_STACK_NAME).zip index.py ; \
	aws s3 cp $(RDS_STACK_NAME).zip s3://$(ARTIFACT_BUCKET)/$(DATA_PRODUCT_NAME)/lambdas/ --profile $(PROFILE)

lambda-rds-aurora-postgres-redeploy:
	cd cloudformation/lambdas/$(RDS_STACK_NAME) ; \
	zip $(RDS_STACK_NAME).zip index.py ; \
	aws s3 cp $(RDS_STACK_NAME).zip s3://$(ARTIFACT_BUCKET)/$(DATA_PRODUCT_NAME)/lambdas/ --profile $(PROFILE)
	$(MAKE) lambda-rds-aurora-postgres-update-function

lambda-rds-aurora-postgres-update-function:
	aws lambda update-function-code \
		--function-name lh-$(ENV)-lambda-$(DATA_PRODUCT_NAME)-rds-aurora-postgres-database-init \
		--s3-bucket $(ARTIFACT_BUCKET) \
		--s3-key $(DATA_PRODUCT_NAME)/lambdas/$(RDS_STACK_NAME).zip \
		--profile $(PROFILE)

lambda-rds-aurora-postgres-clean:
	rm -rf cloudformation/lambdas/$(RDS_STACK_NAME)/venv
	rm -rf cloudformation/lambdas/$(RDS_STACK_NAME)/$(RDS_STACK_NAME).zip

lambda-rds-aurora-postgres-incremental:
	cd cloudformation/lambdas/$(RDS_INCREMENTALS_STACK_NAME) ; \
	$(PYTHON) -m venv venv ; \
	source venv/bin/activate ; \
	pip install boto3 ; \
	pip install psycopg2-binary ; \
	pip install traceback ; \
	deactivate ; \
	cd venv/lib/python*/site-packages ; \
	zip -r ../../../../$(RDS_INCREMENTALS_STACK_NAME).zip .

	cd cloudformation/lambdas/$(RDS_INCREMENTALS_STACK_NAME) ; \
	zip $(RDS_INCREMENTALS_STACK_NAME).zip index.py ; \
	aws s3 cp $(RDS_INCREMENTALS_STACK_NAME).zip s3://$(ARTIFACT_BUCKET)/$(DATA_PRODUCT_NAME)/lambdas/ --profile $(PROFILE)

lambda-rds-aurora-postgres-incremental-update-function:
	aws lambda update-function-code \
		--function-name lh-$(ENV)-lambda-$(DATA_PRODUCT_NAME)-rds-aurora-postgres-incremental  \
		--s3-bucket $(ARTIFACT_BUCKET) \
		--s3-key $(DATA_PRODUCT_NAME)/lambdas/$(RDS_INCREMENTALS_STACK_NAME).zip \
		--profile $(PROFILE)

lambda-rds-aurora-postgres-incremental-clean:
	rm -rf cloudformation/lambdas/$(RDS_INCREMENTALS_STACK_NAME)/venv
	rm -rf cloudformation/lambdas/$(RDS_INCREMENTALS_STACK_NAME)/$(RDS_INCREMENTALS_STACK_NAME).zip

lambda-rds-aurora-postgres-incremental-redeploy: lambda-rds-aurora-postgres-incremental \
	lambda-rds-aurora-postgres-incremental-update-function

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

redeploy-stack:
	$(MAKE) delete-and-wait-for-stack
	$(MAKE) create-and-wait-for-stack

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

# Error: Password is not available.
# Wait at least 4 minutes after launching an instance before
# trying to retrieve the auto-generated password.
get-powerbi-windows-password:
	@INSTANCE_ID=$(shell aws cloudformation describe-stacks \
		--stack-name $(DATA_PRODUCT_NAME)-$(ENV)-ec2-powerbi-gateway \
		--query 'Stacks[0].Outputs[?OutputKey==`InstanceId`].OutputValue' --output text \
		--region "${REGION}" \
		--profile "${PROFILE}") ; \
	KEY_ID=$(shell aws cloudformation describe-stacks \
		--stack-name $(DATA_PRODUCT_NAME)-$(ENV)-ec2-powerbi-gateway \
		--query 'Stacks[0].Outputs[?OutputKey==`KeyPairId`].OutputValue' --output text \
		--region "${REGION}" \
		--profile "${PROFILE}") ; \
	aws ssm get-parameter \
		--name /ec2/keypair/$$KEY_ID \
		--query 'Parameter.Value' --output text \
		--with-decryption \
		--region "${REGION}" \
		--profile "${PROFILE}" > ec2_powerbi_windows_key ; \
	aws ec2 get-password-data \
		--instance-id $$INSTANCE_ID \
		--priv-launch-key ec2_powerbi_windows_key \
		--query PasswordData --output text \
	    --region "${REGION}" \
		--profile "${PROFILE}" ; \
	rm ec2_powerbi_windows_key

ssm-session-powerbi-data-gateway:
	SSM_INSTANCE_ID=$(shell aws cloudformation describe-stacks \
		--stack-name $(DATA_PRODUCT_NAME)-$(ENV)-ec2-powerbi-gateway \
		--query 'Stacks[0].Outputs[?OutputKey==`InstanceId`].OutputValue' --output text \
		--region "${REGION}" \
		--profile "${PROFILE}") $(MAKE) ssm-session

ssm-session:
	aws ssm start-session \
		--target $(SSM_INSTANCE_ID) \
		--document-name AWS-StartPortForwardingSession \
		--parameters "portNumber=3389, localPortNumber=13389" \
		--region "${REGION}" \
	  --profile "${PROFILE}"


create-glue-jobs:
	FILES="$(GLUE_ETL_SRC)/templates/gjobs/*" ; \
	for f in $$FILES ; do \
		#echo "Processing job template: $$f" ; \
		THIS_STACK_NAME=`basename -s .json "$$f"` ; \
		echo -e "${GREEN}Creating Glue job: $$THIS_STACK_NAME${NO_COLOR}" ; \
		aws cloudformation create-stack \
			--stack-name $(DATA_PRODUCT_NAME)-$(ENV)-$$THIS_STACK_NAME \
			--template-body file://$$f \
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
		#echo "Processing job template: $$f" ; \
		THIS_STACK_NAME=`basename -s .json "$$f"` ; \
		echo -e "${GREEN}Updating Glue job: $$THIS_STACK_NAME${NO_COLOR}" ; \
		aws cloudformation update-stack \
			--stack-name $(DATA_PRODUCT_NAME)-$(ENV)-$$THIS_STACK_NAME \
			--template-body file://$$f \
			--parameters ParameterKey=Environment,ParameterValue=$(ENV) \
			--capabilities CAPABILITY_NAMED_IAM \
			--region $(REGION) \
			--profile $(PROFILE) \
			--disable-rollback ; \
	done

delete-glue-jobs:
	FILES="$(GLUE_JOB_PATH)/*" ; \
	for f in $$FILES ; do \
		#echo "Processing job template: $$f" ; \
		THIS_STACK_NAME=`basename -s .json "$$f"` ; \
		echo -e "${GREEN}Deleting Glue job: $$THIS_STACK_NAME${NO_COLOR}" ; \
		aws cloudformation delete-stack \
			--stack-name $(DATA_PRODUCT_NAME)-$(ENV)-$$THIS_STACK_NAME \
			--region $(REGION) \
			--profile $(PROFILE) ; \
	done

create-glue-workflows:
	FILES="$(GLUE_WORKFLOW_PATH)/*" ; \
	for f in $$FILES ; do \
		#echo "Processing workflow template: $$f" ; \
		THIS_STACK_NAME=`basename -s .json "$$f"` ; \
		echo -e "${GREEN}Creating Glue workflow: $$THIS_STACK_NAME${NO_COLOR}" ; \
		aws cloudformation create-stack \
			--stack-name $(DATA_PRODUCT_NAME)-$(ENV)-$$THIS_STACK_NAME \
			--template-body file://$$f \
			--parameters ParameterKey=Environment,ParameterValue=$(ENV) \
			--capabilities CAPABILITY_NAMED_IAM \
			--region $(REGION) \
			--profile $(PROFILE) \
			--disable-rollback \
			--timeout-in-minutes 25 ; \
	done

update-glue-workflows:
	FILES="$(GLUE_WORKFLOW_PATH)/*" ; \
	for f in $$FILES ; do \
		#echo "Processing workflow template: $$f" ; \
		THIS_STACK_NAME=`basename -s .json "$$f"` ; \
		echo -e "${GREEN}Updating Glue workflow: $$THIS_STACK_NAME${NO_COLOR}" ; \
		aws cloudformation update-stack \
			--stack-name $(DATA_PRODUCT_NAME)-$(ENV)-$$THIS_STACK_NAME \
			--template-body file://$$f \
			--parameters ParameterKey=Environment,ParameterValue=$(ENV) \
			--capabilities CAPABILITY_NAMED_IAM \
			--region $(REGION) \
			--profile $(PROFILE) \
			--disable-rollback ; \
	done

delete-glue-workflows:
	FILES="$(GLUE_WORKFLOW_PATH)/*" ; \
	for f in $$FILES ; do \
		#echo "Processing workflow template: $$f" ; \
		THIS_STACK_NAME=`basename -s .json "$$f"` ; \
		echo -e "${GREEN}Deleting Glue workflow: $$THIS_STACK_NAME${NO_COLOR}" ; \
		aws cloudformation delete-stack \
			--stack-name $(DATA_PRODUCT_NAME)-$(ENV)-$$THIS_STACK_NAME \
			--region $(REGION) \
			--profile $(PROFILE) ; \
	done

redeploy-etl: 
	@echo -e "${GREEN}Starting GtN Glue Jobs and Workflows re-deployment...${NO_COLOR}"
	cd $(GLUE_ETL_ROOT)
	-git checkout $(GLUE_ETL_BRANCH)
	-git pull
	-$(MAKE) create-glue-jobs
	-$(MAKE) create-glue-workflows
	-$(MAKE) update-glue-jobs
	-$(MAKE) update-glue-workflows
	@echo -e "${GREEN}GtN Glue Jobs and Workflows re-deployment complete${NO_COLOR}"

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

all: clean
	@echo -e "${GREEN}Starting GtN infrastructure and application deployment...${NO_COLOR}"

	## ENV=$(ENV) PROFILE=$(PROFILE) STACK=s3-glue-portal-scraping $(MAKE) create-and-wait-for-stack
	ENV=$(ENV) PROFILE=$(PROFILE) STACK=pipeline-rds-etl $(MAKE) create-and-wait-for-stack
	ENV=$(ENV) PROFILE=$(PROFILE) STACK=pipeline-rds-ddl $(MAKE) create-and-wait-for-stack
	ACCOUNT_ID=$(ACCOUNT_ID_$(ENV)) ENV=$(ENV) PROFILE=$(PROFILE) $(MAKE) lambda-rds-aurora-postgres
	ENV=$(ENV) PROFILE=$(PROFILE) STACK=rds-aurora-postgres $(MAKE) create-and-wait-for-stack
	ACCOUNT_ID=$(ACCOUNT_ID_$(ENV)) ENV=$(ENV) PROFILE=$(PROFILE) $(MAKE) lambda-rds-aurora-postgres-incremental
	ENV=$(ENV) PROFILE=$(PROFILE) STACK=rds-aurora-postgres-incremental $(MAKE) create-and-wait-for-stack
	ENV=$(ENV) PROFILE=$(PROFILE) STACK=ec2-powerbi-gateway $(MAKE) create-and-wait-for-stack
	ENV=$(ENV) PROFILE=$(PROFILE) STACK=iam-glue-role-lambda $(MAKE) create-and-wait-for-stack
	ENV=$(ENV) PROFILE=$(PROFILE) STACK=glue-connection-aurora-postgres $(MAKE) create-and-wait-for-stack
	ENV=$(ENV) PROFILE=$(PROFILE) STACK=glue-connection-jde-oracle TEMPLATE=glue-connection PARAMETERS=$(ENV)/glue-connection-jde $(MAKE) create-and-wait-for-stack
	ENV=$(ENV) PROFILE=$(PROFILE) $(MAKE) create-glue-jobs
	ENV=$(ENV) PROFILE=$(PROFILE) $(MAKE) create-glue-workflows

	@echo -e "${GREEN}GtN application stacks successfully deployed${NO_COLOR}\n"

	@echo -e "${GREEN}Setting termination and stack policy on: rds-aurora-postgres${NO_COLOR}"
	ENV=$(ENV) PROFILE=$(PROFILE) STACK=rds-aurora-postgres make enable-termination-protection
	ENV=$(ENV) PROFILE=$(PROFILE) STACK=rds-aurora-postgres make set-policy-deny

	@echo -e "${GREEN}GtN deployment complete${NO_COLOR}\n"

all-delete:
	@echo -e "${GREEN}Starting GtN infrastructure and application tear-down...${NO_COLOR}"

	ENV=$(ENV) PROFILE=$(PROFILE) $(MAKE) delete-glue-workflows
	ENV=$(ENV) PROFILE=$(PROFILE) $(MAKE) delete-glue-jobs
	ENV=$(ENV) PROFILE=$(PROFILE) STACK=glue-connection-jde-oracle make delete-and-wait-for-stack
	ENV=$(ENV) PROFILE=$(PROFILE) STACK=glue-connection-aurora-postgres make delete-and-wait-for-stack
	ENV=$(ENV) PROFILE=$(PROFILE) STACK=iam-glue-role-lambda make delete-and-wait-for-stack
	ENV=$(ENV) PROFILE=$(PROFILE) STACK=ec2-powerbi-gateway $(MAKE) delete-and-wait-for-stack
	ENV=$(ENV) PROFILE=$(PROFILE) STACK=rds-aurora-postgres-incremental $(MAKE) delete-and-wait-for-stack
	ENV=$(ENV) PROFILE=$(PROFILE) STACK=rds-aurora-postgres $(MAKE) disable-termination-protection delete-and-wait-for-stack
	ENV=$(ENV) PROFILE=$(PROFILE) STACK=pipeline-rds-ddl $(MAKE) delete-and-wait-for-stack
	ENV=$(ENV) PROFILE=$(PROFILE) STACK=pipeline-rds-etl $(MAKE) delete-and-wait-for-stack

	## ENV=$(ENV) PROFILE=$(PROFILE) STACK=s3-glue-portal-scraping $(MAKE) delete-and-wait-for-stack
	
	## @echo -e "${YELLOW}S3 bucket data has been retained. Don't forget to delete contents before redeploying!${NO_COLOR}\n"
	@echo -e "${GREEN}GtN application stacks successfully deleted${NO_COLOR}\n"

delete-s3-buckets:
	BUCKET_NAME=lfs-lh-$(ENV)-portal-scraping-$(REGION)-$(ACCOUNT_ID_$(ENV)) $(MAKE) empty-and-delete-bucket

empty-and-delete-bucket:
	-aws s3 rm s3://$(BUCKET_NAME) --recursive --region "${REGION}" --profile "${PROFILE}"
	-aws s3api delete-bucket --bucket $(BUCKET_NAME) --region "${REGION}" --profile "${PROFILE}"
