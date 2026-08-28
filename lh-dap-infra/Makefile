ORG        := lifescan
PACKAGE    := lh-dap-infra
TARGET_OS  := linux
SHELL      := /bin/bash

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

STACK_NAME = $(ENV)-$(STACK)
ARTIFACT_BUCKET ?= $(NAMING_CONVENTION_PREFIX)-cb-artifacts-$(ACCOUNT_ID)-$(REGION)

CF_TEMPLATES_PATH ?= $(shell dirname $(shell pwd))/$(PACKAGE)/cloudformation/templates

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
	all all-delete delete-artifact-bucket empty-and-delete-bucket \
	lint validate-template validate-policy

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

create-stack:
	aws cloudformation create-stack \
		--stack-name $(STACK_NAME) \
		--template-body file://cloudformation/templates/$(TEMPLATE).template \
		--parameters file://cloudformation/parameters/$(PARAMETERS).parameters \
		--capabilities CAPABILITY_NAMED_IAM CAPABILITY_AUTO_EXPAND \
		--region $(REGION) \
		--profile $(PROFILE) \
		--disable-rollback \
		--timeout-in-minutes $(TIMEOUT)

update-stack:
	aws cloudformation update-stack \
		--stack-name $(STACK_NAME) \
		--template-body file://cloudformation/templates/$(TEMPLATE).template \
		--parameters file://cloudformation/parameters/$(PARAMETERS).parameters \
		--capabilities CAPABILITY_NAMED_IAM CAPABILITY_AUTO_EXPAND \
		--region $(REGION) \
		--profile $(PROFILE)

update-stack-allow-all:
	aws cloudformation update-stack \
		--stack-name $(STACK_NAME) \
		--template-body file://cloudformation/templates/$(TEMPLATE).template \
		--parameters file://cloudformation/parameters/$(PARAMETERS).parameters \
		--stack-policy-during-update-body file://cloudformation/policies/allow-all.json \
		--capabilities CAPABILITY_NAMED_IAM CAPABILITY_AUTO_EXPAND \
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

wait-for-update:
	aws cloudformation wait stack-update-complete \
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
	STACK=$(STACK) $(MAKE) create-stack wait-for-create
	@echo -e "${GREEN}Successfully created stack: $(STACK)${NO_COLOR}\n"

update-and-wait-for-stack:
	@echo -e "${GREEN}Updating stack: $(STACK_NAME)${NO_COLOR}"
	STACK=$(STACK) $(MAKE) update-stack wait-for-update
	@echo -e "${GREEN}Successfully updated stack: $(STACK)${NO_COLOR}\n"

delete-and-wait-for-stack:
	@echo -e "${GREEN}Deleting stack: $(STACK_NAME)${NO_COLOR}"
	STACK=$(STACK) $(MAKE) delete-stack wait-for-delete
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

validate-policy:
# pip install cfn-policy-validator
	cfn-policy-validator validate \
		--template-path ./cloudformation/templates/$(TEMPLATE).template \
		--parameters "Environment=$(ENV)" \
		--region $(REGION) \
		--profile $(PROFILE) 

update-stacks:
	FILES="$(CF_TEMPLATES_PATH)/*" ; \
	for f in $$FILES ; do \
		THIS_STACK_NAME=`basename -s .template "$$f"` ; \
		STACK=$$THIS_STACK_NAME $(MAKE) update-and-wait-for-stack ; \
	done

all:
	@echo -e "${GREEN}Starting Data Analytics Platform (DAP) infrastructure deployment...${NO_COLOR}"

	STACK=iam-saml-idp TEMPLATE=iam-saml-idp-$(ENV) PARAMETERS=empty $(MAKE) create-and-wait-for-stack
	## STACK=vpc-natgw-eips $(MAKE) create-and-wait-for-stack
	STACK=vpc $(MAKE) create-and-wait-for-stack
	STACK=vpc-workspaces-stub $(MAKE) create-and-wait-for-stack
	STACK=vpc-peering-connection-workspaces TEMPLATE=vpc-peering-connection PARAMETERS=$(ENV)/vpc-peering-connection-workspaces $(MAKE) create-and-wait-for-stack
	## STACK=vpc-peering-connection-tableau TEMPLATE=vpc-peering-connection PARAMETERS=$(ENV)/vpc-peering-connection-tableau $(MAKE) create-and-wait-for-stack
	STACK=vpc-peering-routes-workspaces $(MAKE) create-and-wait-for-stack
	## STACK=vpc-peering-routes-tableau $(MAKE) create-and-wait-for-stack

# iam-devops-role: only create these roles in nonprod, preprod, and prod accounts
ifeq ($(ENV),nonprod)
	STACK=iam-devops-role $(MAKE) create-and-wait-for-stack
else ifeq ($(ENV),preprod)
	STACK=iam-devops-role $(MAKE) create-and-wait-for-stack
else ifeq ($(ENV),prod)
	STACK=iam-devops-role $(MAKE) create-and-wait-for-stack
endif

# iam-engineer-role: only nonprod gets the engineer role, other environments get the support role
ifeq ($(ENV), nonprod)
	STACK=iam-engineer-role $(MAKE) create-and-wait-for-stack
	STACK=iam-admin-role $(MAKE) create-and-wait-for-stack
else ifeq ($(ENV),'nonprod-test')
	STACK=iam-engineer-role $(MAKE) create-and-wait-for-stack
else
	STACK=iam-support-role $(MAKE) create-and-wait-for-stack
endif

	STACK=s3-codebuild-artifacts $(MAKE) create-and-wait-for-stack
	STACK=s3-bronze-jde TEMPLATE=s3-generic-datasource PARAMETERS=$(ENV)/s3-bronze-jde $(MAKE) create-and-wait-for-stack
	STACK=s3-silver-jde TEMPLATE=s3-generic-datasource PARAMETERS=$(ENV)/s3-silver-jde $(MAKE) create-and-wait-for-stack
	STACK=s3-bronze-sftp TEMPLATE=s3-generic-datasource PARAMETERS=$(ENV)/s3-bronze-sftp $(MAKE) create-and-wait-for-stack
	STACK=s3-silver-sftp TEMPLATE=s3-generic-datasource PARAMETERS=$(ENV)/s3-silver-sftp $(MAKE) create-and-wait-for-stack
	STACK=s3-bronze-salesforce TEMPLATE=s3-generic-datasource PARAMETERS=$(ENV)/s3-bronze-salesforce $(MAKE) create-and-wait-for-stack
	STACK=s3-silver-salesforce TEMPLATE=s3-generic-datasource PARAMETERS=$(ENV)/s3-silver-salesforce $(MAKE) create-and-wait-for-stack
	STACK=s3-bronze-inbound $(MAKE) create-and-wait-for-stack
	STACK=s3-bronze-citrix $(MAKE) create-and-wait-for-stack
	STACK=s3-glue-scripts $(MAKE) create-and-wait-for-stack
	STACK=s3-gold-logs $(MAKE) create-and-wait-for-stack
	STACK=s3-silver-citrix $(MAKE) create-and-wait-for-stack
	STACK=s3-gold-outbound $(MAKE) create-and-wait-for-stack

	STACK=iam-bronze-glue-rw $(MAKE) create-and-wait-for-stack
	STACK=iam-bronze-inbound-ro $(MAKE) create-and-wait-for-stack
	STACK=iam-glue-notify-rw $(MAKE) create-and-wait-for-stack
	STACK=iam-gold-glue-rw $(MAKE) create-and-wait-for-stack
	STACK=iam-outbound-rw-role $(MAKE) create-and-wait-for-stack
	STACK=iam-redshift-rw $(MAKE) create-and-wait-for-stack
	STACK=iam-sf-exe $(MAKE) create-and-wait-for-stack
	STACK=iam-silver-glue-rw $(MAKE) create-and-wait-for-stack
	STACK=iam-bronze-lambda-rw-role $(MAKE) create-and-wait-for-stack
	STACK=iam-gold-outbound-rw-role TEMPLATE=iam-layer-outbound-rw-role PARAMETERS=$(ENV)/iam-gold-outbound-rw-role $(MAKE) create-and-wait-for-stack

	STACK=codestar-bitbucket $(MAKE) create-and-wait-for-stack
	@echo -e "${YELLOW}The CodeStar connection must be authenticated before the CodePipeline projects will run successfully.${NO_COLOR}\n"

	STACK=sns-topic-failure $(MAKE) create-and-wait-for-stack
	STACK=sns-topic-success $(MAKE) create-and-wait-for-stack

	STACK=glue-security-group $(MAKE) create-and-wait-for-stack

	STACK=redshift $(MAKE) create-and-wait-for-stack

	@echo -e "${GREEN}Data Analytics Platform (DAP) stacks successfully deployed${NO_COLOR}\n"

	@echo -e "${GREEN}Setting termination and stack policy on: iam-saml-idp${NO_COLOR}"
	STACK=iam-saml-idp make enable-termination-protection
	STACK=iam-saml-idp make set-policy-deny

	@echo -e "${GREEN}Setting termination and stack policy on: vpc-natgw-eips${NO_COLOR}"
	STACK=vpc-natgw-eips make enable-termination-protection
	STACK=vpc-natgw-eips make set-policy-deny

	@echo -e "${GREEN}Data Analytics Platform (DAP) deployment complete${NO_COLOR}\n"

all-update:
	@echo -e "${GREEN}Starting Data Analytics Platform (DAP) infrastructure update...${NO_COLOR}"

	-STACK=iam-saml-idp TEMPLATE=iam-saml-idp-$(ENV) PARAMETERS=empty $(MAKE) update-and-wait-for-stack
	# STACK=vpc-natgw-eips $(MAKE) update-and-wait-for-stack
	-STACK=vpc $(MAKE) update-and-wait-for-stack
	-STACK=vpc-peering-connection-workspaces TEMPLATE=vpc-peering-connection PARAMETERS=$(ENV)/vpc-peering-connection-workspaces $(MAKE) update-and-wait-for-stack
	-STACK=vpc-peering-connection-tableau TEMPLATE=vpc-peering-connection PARAMETERS=$(ENV)/vpc-peering-connection-tableau $(MAKE) update-and-wait-for-stack
	-STACK=vpc-peering-routes-workspaces $(MAKE) update-and-wait-for-stack
	-STACK=vpc-peering-routes-tableau $(MAKE) update-and-wait-for-stack

# iam-devops-role: only create these roles in nonprod, preprod, and prod accounts
ifeq ($(ENV),nonprod)
	-STACK=iam-devops-role $(MAKE) update-and-wait-for-stack
else ifeq ($(ENV),preprod)
	-STACK=iam-devops-role $(MAKE) update-and-wait-for-stack
else ifeq ($(ENV),prod)
	-STACK=iam-devops-role $(MAKE) update-and-wait-for-stack
endif

# iam-engineer-role: only nonprod gets the engineer role, other environments get the support role
ifeq ($(ENV), nonprod)
	-STACK=iam-engineer-role $(MAKE) update-and-wait-for-stack
else ifeq ($(ENV),'nonprod-test')
	-STACK=iam-engineer-role $(MAKE) update-and-wait-for-stack
else
	-STACK=iam-support-role $(MAKE) update-and-wait-for-stack
endif

	-STACK=s3-bronze-jde TEMPLATE=s3-thirdparty PARAMETERS=$(ENV)/s3-bronze-jde $(MAKE) create-and-wait-for-stack
	-STACK=s3-silver-jde TEMPLATE=s3-thirdparty PARAMETERS=$(ENV)/s3-silver-jde $(MAKE) create-and-wait-for-stack
	-STACK=iam-bronze-glue-rw $(MAKE) update-and-wait-for-stack
	-STACK=iam-bronze-inbound-ro $(MAKE) update-and-wait-for-stack
	-STACK=iam-glue-notify-rw $(MAKE) update-and-wait-for-stack
	-STACK=iam-gold-glue-rw $(MAKE) update-and-wait-for-stack
	-STACK=iam-outbound-rw-role $(MAKE) update-and-wait-for-stack
	-STACK=iam-redshift-rw $(MAKE) update-and-wait-for-stack
	-STACK=iam-sf-exe $(MAKE) update-and-wait-for-stack
	-STACK=iam-silver-glue-rw $(MAKE) update-and-wait-for-stack
	-STACK=iam-bronze-lambda-rw-role $(MAKE) update-and-wait-for-stack

	-STACK=codestar-bitbucket $(MAKE) update-and-wait-for-stack
	
	-STACK=s3-bronze-inbound $(MAKE) update-and-wait-for-stack
	-STACK=s3-bronze-citrix $(MAKE) update-and-wait-for-stack
	-STACK=s3-codebuild-artifacts $(MAKE) update-and-wait-for-stack
	-STACK=s3-glue-scripts $(MAKE) update-and-wait-for-stack
	-STACK=s3-silver-citrix $(MAKE) update-and-wait-for-stack

	-STACK=sns-topic-failure $(MAKE) update-and-wait-for-stack
	-STACK=sns-topic-success $(MAKE) update-and-wait-for-stack

	-STACK=glue-security-group $(MAKE) update-and-wait-for-stack

	-STACK=redshift $(MAKE) update-and-wait-for-stack

	@echo -e "${GREEN}Data Analytics Platform (DAP) update complete${NO_COLOR}\n"

all-delete:
	@echo -e "${GREEN}Starting Data Analytics Platform (DAP) infrastructure tear-down...${NO_COLOR}"

	STACK=redshift $(MAKE) delete-and-wait-for-stack
	STACK=glue-security-group $(MAKE) delete-and-wait-for-stack

	STACK=sns-topic-failure $(MAKE) delete-and-wait-for-stack
	STACK=sns-topic-success $(MAKE) delete-and-wait-for-stack

	STACK=s3-bronze-inbound $(MAKE) delete-and-wait-for-stack
	STACK=s3-bronze-citrix $(MAKE) delete-and-wait-for-stack
	STACK=s3-codebuild-artifacts $(MAKE) delete-and-wait-for-stack
	STACK=s3-glue-scripts $(MAKE) delete-and-wait-for-stack
	STACK=s3-silver-citrix $(MAKE) delete-and-wait-for-stack

	STACK=codestar-bitbucket $(MAKE) delete-and-wait-for-stack

	STACK=s3-bronze-jde $(MAKE) delete-and-wait-for-stack
	STACK=s3-silver-jde $(MAKE) delete-and-wait-for-stack
	STACK=iam-bronze-glue-rw $(MAKE) delete-and-wait-for-stack
	STACK=iam-bronze-inbound-ro $(MAKE) delete-and-wait-for-stack
	STACK=iam-glue-notify-rw $(MAKE) delete-and-wait-for-stack
	STACK=iam-gold-glue-rw $(MAKE) delete-and-wait-for-stack
	STACK=iam-outbound-rw-role $(MAKE) delete-and-wait-for-stack
	STACK=iam-redshift-rw $(MAKE) delete-and-wait-for-stack
	STACK=iam-sf-exe $(MAKE) delete-and-wait-for-stack
	STACK=iam-silver-glue-rw $(MAKE) delete-and-wait-for-stack
	STACK=iam-bronze-lambda-rw-role $(MAKE) delete-and-wait-for-stack

# iam-devops-role: only delete these roles in nonprod, preprod, and prod accounts
ifeq ($(ENV),nonprod)
	STACK=iam-devops-role $(MAKE) delete-and-wait-for-stack
else ifeq ($(ENV),preprod)
	STACK=iam-devops-role $(MAKE) delete-and-wait-for-stack
else ifeq ($(ENV),prod)
	STACK=iam-devops-role $(MAKE) delete-and-wait-for-stack
endif

# iam-engineer-role: only nonprod gets the engineer role, other environments get the support role
ifeq ($(ENV), nonprod)
	STACK=iam-engineer-role $(MAKE) delete-and-wait-for-stack
else ifeq ($(ENV),'nonprod-test')
	STACK=iam-engineer-role $(MAKE) delete-and-wait-for-stack
else
	STACK=iam-support-role $(MAKE) delete-and-wait-for-stack
endif

	STACK=vpc-peering-routes-tableau $(MAKE) delete-and-wait-for-stack
	STACK=vpc-peering-routes-workspaces $(MAKE) delete-and-wait-for-stack
	STACK=vpc-peering-connection-tableau TEMPLATE=vpc-peering-connection PARAMETERS=$(ENV)/vpc-peering-connection-tableau $(MAKE) delete-and-wait-for-stack
	STACK=vpc-peering-connection-workspaces TEMPLATE=vpc-peering-connection PARAMETERS=$(ENV)/vpc-peering-connection-workspaces $(MAKE) delete-and-wait-for-stack
	STACK=vpc $(MAKE) delete-and-wait-for-stack

	@echo -e "${RED}You are about to delete the NAT Gateway EIPs which will need to be whitelisted with 3rd party vendors!${NO_COLOR}\n"
	@echo -e "Press CTRL+C to abort or any other key to continue...\n"
	@read pressAnyKeyToContinue
	STACK=vpc-natgw-eips $(MAKE) disable-termination-protection
	STACK=vpc-natgw-eips $(MAKE) delete-and-wait-for-stack

	@echo -e "${RED}You are about to delete the SAML Okta IdP, which requires the Okta team's participation to create and configure anew!${NO_COLOR}\n"
	@echo -e "Press CTRL+C to abort or any other key to continue..."
	@read pressAnyKeyToContinue
	STACK=iam-saml-idp make disable-termination-protection
	STACK=iam-saml-idp TEMPLATE=iam-saml-idp PARAMETERS=empty $(MAKE) delete-and-wait-for-stack

	@echo -e "${YELLOW}S3 bucket data has been retained. Don't forget to delete contents before redeploying!${NO_COLOR}\n"
	@echo -e "${GREEN}Data Analytics Platform (DAP) infrastructure stacks successfully deleted${NO_COLOR}\n"

# empty-s3-buckets:
# 	aws s3api delete-objects --bucket aws-glue-assets-$(ACCOUNT_ID_$(ENV))-$(REGION) \
#   		--delete "$(aws s3api list-object-versions --bucket aws-glue-assets-$(ACCOUNT_ID_$(ENV))-$(REGION) --output=json --query='{Objects: Versions[].{Key:Key,VersionId:VersionId}}')"
# 		--region "${REGION}" \
# 		--profile "${PROFILE}"

delete-artifact-bucket:
	aws s3 rm s3://$(ARTIFACT_BUCKET) --recursive --region "${REGION}" --profile "${PROFILE}"
	aws s3api delete-bucket --bucket $(ARTIFACT_BUCKET) --region "${REGION}" --profile "${PROFILE}"

empty-and-delete-bucket:
	-aws s3 rm s3://$(BUCKET_NAME) --recursive --region "${REGION}" --profile "${PROFILE}"
	-aws s3api delete-bucket --bucket $(BUCKET_NAME) --region "${REGION}" --profile "${PROFILE}"

empty-and-delete-buckets:
	BUCKET_NAME=lh-$(ENV)-cb-artifacts-$(ACCOUNT_ID_$(ENV))-us-east-1 $(MAKE) empty-and-delete-bucket
	BUCKET_NAME=lh-$(ENV)-bronze-citrix-$(REGION)-$(ACCOUNT_ID_$(ENV)) $(MAKE) empty-and-delete-bucket
	BUCKET_NAME=lh-$(ENV)-silver-citrix-$(REGION)-$(ACCOUNT_ID_$(ENV)) $(MAKE) empty-and-delete-bucket
	BUCKET_NAME=lh-$(ENV)-gj-script-$(REGION)-$(ACCOUNT_ID_$(ENV)) $(MAKE) empty-and-delete-bucket
	BUCKET_NAME=lh-$(ENV)-outbound-$(REGION)-$(ACCOUNT_ID_$(ENV)) $(MAKE) empty-and-delete-bucket

dlc:
	cd ../lh-dlc-infra && make all

gtn:
	cd ../lh-gtn-infra && make all
