# lh-dlc-infra

This repository stores all of the Infrastructure as Code (IaC) for the Data Lake Consolidation (DLC) data product.


# Repository
https://bitbucket.org/lifescan/lh-dlc-infra


# Build

## Dependencies

1. [Make](https://www.gnu.org/software/make/)
2. [AWS CLI](https://aws.amazon.com/cli/)


## Makefile

### Variables

The `Makefile` defines the following variables which can be overridden at build time for any of the supported targets:

| Variable                 | Default                                    | Description |
| :---                     | :---                                       | :---        |
| REGION                   | us-east-1                                  | The target AWS region |
| PROFILE_KEY              | lifescan                                   | The AWS Credentials profile prefix to use for accounts and environments. Makefile uses naming convention PROFILE_KEY-ENV as the final profile name |
| ENV                      | nonprod                                    | The target AWS account |
| STACK                    | default                                    | The name of the CloudFormation stack |
| TEMPLATE                 | $(STACK)                                   | The target CloudFormation template file |
| PARAMETERS               | $(ENV)/$(STACK)                            | The target CloudFormation parameters file |
| TIMEOUT                  | 25 (minutes)                               | The CloudFormation engine timeout value |
| POLICY                   | deny-all.json                              | A relative path to a policy to apply while executing the desired operation |
| ACCOUNT_ID               | [711121657991](https://711121657991.signin.aws.amazon.com/console)                               | The target AWS Account ID (nonprod: [711121657991](https://711121657991.signin.aws.amazon.com/console), preprod: [478596192895](https://478596192895.signin.aws.amazon.com/console), prod: [557510210292](https://557510210292.signin.aws.amazon.com/console) |
| ARTIFACT_BUCKET          | lifescan-artifacts-$(ACCOUNT_ID)-$(REGION) | The S3 bucket to use for software build artifacts |
| NAMING_CONVENTION_PREFIX | lh-$(ENV)                                  | The naming convention prefix to use for created resources |
| DATA_PRODUCT_NAME        | dlc                                        | The unique data product identifier to use for stack operations |
| STACK_NAME               | $(DATA_PRODUCT_NAME)-$(ENV)-$(STACK)       | The name used for the stack operation |
| GLUE_ETL_ROOT            | $(shell dirname $(shell pwd))/lh-dlc-etl   | The full directory path to the lh-dlc-etl BitBucket repository |
| GLUE_ETL_SRC             | $(GLUE_ETL_ROOT)/cfn                       | The full directory path to the Glue / Step Function templates |
| GLUE_STEPFUNC_PATH       | $(GLUE_ETL_SRC)/templates/stepfunctions/   | The full directory path to the Step Function templates |
| GLUE_JOB_PATH            | $(GLUE_ETL_SRC)/templates/gjobs/           | The full directory path to the Glue templats |
| GLUE_ETL_BRANCH          | develop                                    | The BitBucket branch used for ETL stack operations |


### Targets

The included `Makefile` supports the following targets, which can also be listed by typing `make(space)(tab)(tab)` in bash:

| Target                              | Description |
| :---                                | :---        |
| env                                 | Prints all Makefile environment variables to the console for environment debugging |
| create-stack                        | Deploys an AWS CloudFormation stack |
| update-stack                        | Updates an AWS CloudFormation stack |
| delete-stack                        | Deletes an AWS CloudFormation stack |
| update-stack-allow-all              | Allows all updates to a stack with a stack policy assigned |
| update-stack-with-policy            | Updates a stack using the specified policy |
| clean                               | Cleans all build, stage and temporary files in the project |
| create-and-wait-for-stack           | Deploys an AWS CloudFormation stack and waits for it to reach "COMPLETE" status |
| deploy-stack                        | Copies a template to S3 |
| wait-for-stack                      | Waits for the specified CloudFormation stack to reach a "COMPLETE" status |
| wait-for-create                     | Waits for the stack to to enter CREATE_COMPLETE |
| wait-for-delete                     | Waits for the stack to be successfully deleted |
| create-and-wait-for-stack           | Creates a stack and waits for it to complete |
| delete-and-wait-for-stack           | Deletes a stack and waits for it to complete |
| set-policy-deny                     | Sets a stack deny policy |
| enable-termination-protection       | Enables termination protection for a stack |
| disable-termination-protection      | Disables termination protection for a stack |
| lint                                | Performs validation on the cloudformation template(s) |
| validate-template                   | Validates template syntax |
| create-glue-jobs                    | Walks through each stack in the Glue ETL repository and issues a create-stack operation |
| update-glue-jobs                    | Walks through each stack in the Glue ETL repository and issues an update-stack operation |
| delete-glue-jobs                    | Walks through each stack in the Glue ETL repository and issues a delete-stack operation |
| create-stepfunctions                | Walks through each stack in the Glue ETL stepfunctions directory and issues a create-stack operation |
| update-stepfunctions                | Walks through each stack in the Glue ETL stepfunctions directory and issues an update-stack operation |
| delete-stepfunctions                | Walks through each stack in the Glue ETL stepfunctions directory and issues a delete-stack operation |
| redeploy-etl                        | Walks through each stack in the Glue ETL gjobs and stepfunctions directory and issues a create-stack operation, followed by an update-stack operation |
| redeploy-etl-with-delete            | Walks through each stack in the Glue ETL gjobs and stepfunctions directory and issues a delete-stack operation, then re-walks the directories to perform a create-stack operation |
| all                                 | Builds and deploys all stacks needed for a complete DLC environment |
| all-delete                          | Deletes all DLC stacks |
| create-feature-branch-workflow      | Creates a dedicated S3 bucket and CI/CD pipeline used to facilitate feature development workflows |
| delete-feature-branch-workflow      | Deletes a dedicated S3 bucket and CI/CD pipeline used to facilitate feature development workflows |


## ETL Feature Branches

This repository supports a developer feature/bugfix branch workflow to provide a sandboxed S3 bucket for ETL related code while iterating, and a CI/CD pipeline to automatically deploy your branch to the bucket on commit.

To get started, make sure your system meets the build dependencies, clone this repository, and run the related create/delete workflow targets to manage your environment. Don't forget to delete your stack when you merge and delete your branch.

    # Clone the DLC Infrastructure Repo
    git clone git@bitbucket.org:lifescan/lh-dlc-infra.git

    # Create a new feature branch workflow for canada-gt
    GLUE_ETL_BRANCH=feature/canada-gt make create-feature-branch-workflow

    # Delete it when done
    GLUE_ETL_BRANCH=feature/canada-gt make create-feature-branch-workflow
