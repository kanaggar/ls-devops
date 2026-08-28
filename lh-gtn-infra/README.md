# gtninfra

The GtN infrastructure repository contains the Infrastructure as Code (Iac) for the GtN AWS environments.


# Repository
https://bitbucket.org/lifescan/gtninfra


# Build

## Dependencies

1. [Make](https://www.gnu.org/software/make/)
2. [AWS CLI](https://aws.amazon.com/cli/)
3. [AWS Session Manager Plugin](https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-working-with-install-plugin.html)
4. [Python](https://www.python.org/)

## Makefile

The included `Makefile` supports the following targets, which can also be listed by typing `make(space)(tab)(tab)` in bash:

| Variable                            | Description |
| :---                                | :---        |
| all                                 | Builds and deploys the all stacks needed for a complete GtN environment |
| clean                               | Cleans all build, stage and temporary files in the project |
| create-and-wait-for-stack           | Deploys an AWS CloudFormation stack and waits for it to reach "COMPLETE" status |
| create-stack                        | Deploys an AWS CloudFormation stack |
| update-stack                        | Updates an AWS CloudFormation stack |
| delete-stack                        | Deletes an AWS CloudFormation stack |
| create-glue-jobs                    | Deploys all AWS Glue jobs in the gtnetljobs repository |
| update-glue-jobs                    | Updates all AWS Glue jobs in the gtnetljobs repository |
| delete-glue-jobs                    | Deletes all AWS Glue jobs in the gtnetljobs repository |
| create-glue-workflows               | Deploys all AWS Glue workflows in the gtnetljobs repository |
| update-glue-workflows               | Updates all AWS Glue workflows in the gtnetljobs repository |
| delete-glue-workflows               | Deletes all AWS Glue workflows in the gtnetljobs repository |
| lambdas                             | Builds and deploys all lambdas in the project |
| lambda-rds-aurora-postgres          | Builds and deploys the Custom Resource lambda responsible for initializing the RDS Postgres database |
| lambda-rds-aurora-postgres-clean    | Removes the python virtual environment and all build files associated with the lambda |
| lambda-rds-aurora-postgres-redeploy | Builds a new lambda zip, uploads it to S3 and updates the function source |
| lint                                | Performs validation on the cloudformation template(s) |
| powerbi-session                     | Establishes an SSM session with the PowerBI Gateway EC2 instance |
| wait-for-stack                      | Waits for the specified CloudFormation stack to reach a "COMPLETE" status |

### Variables

The `Makefile` defines the following variables which can be overridden at build time for any of the supported targets:

| Variable            | Default                                    | Description |
| :---                | :---                                       | :---        |
| REGION              | us-east-1                                  | The target AWS region |
| PROFILE             | lifescan-preprod                           | The target AWS credentials profile |
| ENV                 | nonprod                                    | The target AWS account |
| STACK               | default                                    | The name of the CloudFormation stack |
| TEMPLATE            | $(STACK)                                   | The target CloudFormation template file |
| PARAMETERS          | $(ENV)/$(STACK)                            | The target CloudFormation parameters file |
| TIMEOUT             | 25 (minutes)                               | The CloudFormation engine timeout value |
| ACCOUNT_ID          | 711121657991                               | The target AWS Account ID (nonprod: 711121657991, preprod: 478596192895, prod: 557510210292 |
| PYTHON              | $(shell which python3.11)                  | The local path to the Python executable |
| GLUE_WORKFLOW_PATH  | ../gtnetljobs/gtnApp/cfn/gwfs/             | The local path to the gtnetljobs repository with the Glue workflows |
| GLUE_JOB_PATH       | ../gtnetljobs/gtnApp/cfn/outputs/$(ENV)    | The local path to the gtnetljobs repository with the Glue jobs |
| ARTIFACT_BUCKET     | lifescan-artifacts-$(ACCOUNT_ID)-$(REGION) | The S3 bucket to use for software build artifacts |


For example, we can create a new stack in us-east-2 (Ohio) using a custom local profile named lifescan-preprod:

    # Override region and profile variables at build time
    PROFILE=lifescan-preprod REGION=us-east-2 make create-stack


# CloudFormation

The `cloudformation` directory contains template and parameter files that are used to deploy the entire environment in a consistent, automated manner in alignment with AWS and DevOps best practices.

### Deployment

To build the lambdas and deploy the CloudFormation, simply run the `create` target in the supplied `Makefile` for the desired stack. An example of each stack deployment can be found in the `make all` target.


    # Create the VPC for the nonprod environment
    STACK=vpc make create-stack

    # Update the VPC for the nonprod environment
    STACK=vpc make update-stack

    # Delete the nonprod VPC
    STACK=vpc make delete-stack

    ---

    # Create the VPC for the preprod environment
    ENV=preprod PROFILE=lifescan-preprod STACK=vpc make create-stack

    # Update the VPC for the preprod environment
    ENV=preprod PROFILE=lifescan-preprod STACK=vpc make update-stack

    # Delete the preprod VPC
    ENV=preprod PROFILE=lifescan-preprod STACK=vpc make delete-stack

    ---

    # Deploy all stacks to nonprod
    make all

    # Deploy all stacks to preprod
    ACCOUNT_ID=478596192895 ENV=preprod PROFILE=lifescan-preprod make all

    # Deploy all stacks to prod
    ACCOUNT_ID=557510210292 ENV=prod PROFILE=lifescan-prod make all


# Standards & Conventions

The following standards and conventions are used in this project.

### Formatting

#### CloudFormation Parameters

When defining parameters, the `Type` comes first, followed by the `Description`, then the `Default` followed by remaining arguments in arbitrary order. For example:

    BitBucketConnectionArnParameterName:
        Type: String
        Description: The name of the SSM parameter to store the CodeStar BitBucket connection ARN
        Default: /codestar/bitbucket/arn

All templates use an `AppName` and `Environment` parameters to construct resource names using the convention `${AppName}-${Environment}-resource-name`.

#### Spacing

One space between parameter, resource and output objects, 2 spaces between parameters, resources, and outputs.


## Tagging

The following tagging structure is used for all resources in the account.

    Tags:
    - Key: Name
        Value: my-resource-name
    - Key: Environment
        Value: !Ref Environment
    - Key: Owner
        Value: mwitzel@lifescan.com
    - Key: Project
        Value: GtN
    - Key: BusinessUnit
        Value: Finance

# Third Party Vendors

This project makes use of Third Party services that require LifeScan to provide source IP addresses to access services. The Elastic IP addresses
used by NAT Gateways are defined in `cloudformation/templates/vpc-nat-gateway-eips.template` and exported as stack output variables. The public IP addresses must be submitted to JDE and Model N before the AWs Glue connections that use these services will work.

### JDE

All requests for Oracle JDE connections are made through Danielle Dickertt <ddickert@lifescan.com>.

### Model N

Connections to Model N require a VPC Endpoint. Before a connection can be established, a ticket must be submitted to Model N requesting they add the AWS Account ID of the account you wish to connect.

Points of contact for Model N are Kumar Shukla <kshukla@modeln.com> and Alisher Yuldashev <ayuldash@lifescan.com>.

1. Provide account number
2. Fill our the Model N Account Request Form (using the hostname provided by Model N. Ex: lifescan-prod-rodb.cloud.modeln.com). Wait.
3. Model N adds the account number to their end of the VPC endpoint policy
4. Model N creates the database account and provides the credentials
5. Create the VPC endpoint and send Model N the private DNS name of the endpoint
6. Create secret in AWS Secrets Manager with the username, password, connection string url and driver class.

When ready to deploy the endpoint, set the `vpc-endpoint-modeln` template `PrivateDnsEnabled` parameter to `false` and deploy using CloudFormation. After the stack has completed, provide the endpoint to Model N. After the endpoint connection has been accepted, set the `PrivateDnsEnabled` parameter to true, and update the CloudFormation stack.

# Manual Configurations

After all of the CloudFormation templates have been deployed, the following manual steps are needed to complete the configuration of the environment.

## Okta

https://saml-doc.okta.com/SAML_Docs/How-to-Configure-SAML-2.0-for-Amazon-Web-Service.html?baseAdminUrl=https://lifescan-admin.okta.com&app=amazon_aws&instanceId=0oawf9lfd0oIsxuLf357



1. Update the pending CodeStar BitBucket connection

    Navigate to the CodeStar connections in the AWS Console. Select the "BitBucket" connection and then click the "update pending connection" button. This
    will launch an OAuth window prompting authentication to BitBucket.

    bitbucket-codestar@corp.lifescan.com is the service account that's been allocated to this project from the Corporate Infrastructure team, specifically
    Pat Walters <pwalter1@lifescan.com>.

    After successful authentication, a new dialog window will appear. Click into the search box and select the "lifecsan" BitBucket app and click the "connect" button.

2. Run the CodePipelines


## AWS Secrets

Third party vendor supplied passwords are manually entered into AWS Secrets Manager instead of being hardcoded in this IaC codebase. When the secrets are created, they must have a policy attached that allows the `lfs-${Environment}-glue-role` to retrieve the secret.

### Policies

##### Nonprod

```
{
  "Version" : "2012-10-17",
  "Statement" : [ {
    "Effect" : "Allow",
    "Principal" : {
      "AWS" : "arn:aws:iam::711121657991:role/lfs-nonprod-glue-role"
    },
    "Action" : "secretsmanager:GetSecretValue",
    "Resource" : "*"
  } ]
}
```

##### Prod

```
{
  "Version" : "2012-10-17",
  "Statement" : [ {
    "Effect" : "Allow",
    "Principal" : {
      "AWS" : "arn:aws:iam::557510210292:role/lfs-prod-glue-role"
    },
    "Action" : "secretsmanager:GetSecretValue",
    "Resource" : "*"
  } ]
}
```

The list of manually created secrets are:

1. modeln-oracle
2. citrix-sftp
3. jde-oracle


### RDS Snapshots

When deploying the `rds-aurora-postgres` stack with the `DBSnapshotName` specified, CloudFormation will look for the AWS Secret specified in the `DBSnapshotSecretsName` parameter to retrieve the credentials used by the snapshot. The snapshot credentials JSON must match the following structure:

```
{
  "DBPassword": "myMasterPassword",
  "GtnAppUserPassword": "myGtnAppUserPassword",
  "GtnAppReportingPassword": "myGtnAppReportingPassword"
}
```

After the stack has been deployed, the secret containing the snaphost credentials can be deleted.

## VPC CIDR Allocations

The Data Analytics Platform has been allocated the following IP space for all accounts, VPCs, and networking needs.

  10.24.0.0/16 (65,535 hosts)

This CIDR has been allocated as follows:

/21 (2048 hosts)
/22 (1024 hosts)
/24 (254 hosts)

### Nonprod

10.24.0.0/21 - VPC Data Platform
  - 10.24.0.0/24 Public Subnet AZ1
  - 10.24.1.0/24 Public Subnet AZ2
  - 10.24.2.0/24 Private Subnet AZ1
  - 10.24.3.0/24 Private Subnet AZ2
  - 10.24.4.0/24 Database Subnet AZ1
  - 10.24.5.0/24 Database Subnet AZ2
  - 10.24.6.0/24 Unallocated
  - 10.24.7.0/24 Unallocated

10.24.8.0/21 - Workspaces VPC
  - 10.24.8.0/24 Private Subnet AZ1
  - 10.24.9.0/24 Private Subnet AZ2
  - 10.24.10.0/24 Private Subnet AZ1b
  - 10.24.11.0/24 Private Subnet AZ4
  - 10.24.12.0/24 Private Subnet AZ5
  - 10.24.13.0/24 Private Subnet AZ6
  - 10.24.14.0/24 Unallocated
  - 10.24.15.0/24 Unallocated

10.24.16.0/21 - Extra VPC 1
  - 10.24.16.0/24 Public Subnet AZ1
  - 10.24.17.0/24 Public Subnet AZ2
  - 10.24.18.0/24 Private Subnet AZ1
  - 10.24.19.0/24 Private Subnet AZ1
  - 10.24.20.0/24 Database Subnet AZ1
  - 10.24.21.0/24 Database Subnet AZ1
  - 10.24.22.0/24 Unallocated
  - 10.24.23.0/24 Unallocated

10.24.24.0/21 - Extra VPC 2
  - 10.24.24.0/24 Public Subnet AZ1
  - 10.24.25.0/24 Public Subnet AZ2
  - 10.24.26.0/24 Private Subnet AZ1
  - 10.24.27.0/24 Private Subnet AZ1
  - 10.24.28.0/24 Database Subnet AZ1
  - 10.24.29.0/24 Database Subnet AZ1
  - 10.24.30.0/24 Unallocated
  - 10.24.31.0/24 Unallocated

### PreProd

10.24.32.0/21 - VPC Data Products
  - 10.24.32.0/24 Public Subnet AZ1
  - 10.24.33.0/24 Public Subnet AZ2
  - 10.24.34.0/24 Private Subnet AZ1
  - 10.24.35.0/24 Private Subnet AZ2
  - 10.24.36.0/24 Database Subnet AZ1
  - 10.24.37.0/24 Database Subnet AZ2
  - 10.24.38.0/24 Unallocated
  - 10.24.39.0/24 Unallocated

10.24.40.0/21 - Workspaces VPC
  - 10.24.40.0/24 Private Subnet AZ1
  - 10.24.41.0/24 Private Subnet AZ2
  - 10.24.42.0/24 Private Subnet AZ1
  - 10.24.43.0/24 Private Subnet AZ1
  - 10.24.44.0/24 Private Subnet AZ1
  - 10.24.45.0/24 Private Subnet AZ1
  - 10.24.46.0/24 Unallocated
  - 10.24.47.0/24 Unallocated

10.24.48.0/21 - Extra VPC 1
  - 10.24.48.0/24 Public Subnet AZ1
  - 10.24.49.0/24 Public Subnet AZ2
  - 10.24.50.0/24 Private Subnet AZ1
  - 10.24.51.0/24 Private Subnet AZ1
  - 10.24.52.0/24 Database Subnet AZ1
  - 10.24.53.0/24 Database Subnet AZ1
  - 10.24.54.0/24 Unallocated
  - 10.24.55.0/24 Unallocated

10.24.56.0/21 - Extra VPC 2
  - 10.24.56.0/24 Public Subnet AZ1
  - 10.24.57.0/24 Public Subnet AZ2
  - 10.24.58.0/24 Private Subnet AZ1
  - 10.24.59.0/24 Private Subnet AZ1
  - 10.24.60.0/24 Database Subnet AZ1
  - 10.24.61.0/24 Database Subnet AZ1
  - 10.24.62.0/24 Unallocated
  - 10.24.63.0/24 Unallocated

### Prod

10.24.64.0/21 - VPC Data Products
  - 10.24.64.0/24 Public Subnet AZ1
  - 10.24.65.0/24 Public Subnet AZ2
  - 10.24.66.0/24 Private Subnet AZ1
  - 10.24.67.0/24 Private Subnet AZ2
  - 10.24.68.0/24 Database Subnet AZ1
  - 10.24.69.0/24 Database Subnet AZ2
  - 10.24.70.0/24 Unallocated
  - 10.24.71.0/24 Unallocated

10.24.72.0/21 - Workspaces VPC
  - 10.24.72.0/24 Private Subnet AZ1
  - 10.24.73.0/24 Private Subnet AZ2
  - 10.24.74.0/24 Private Subnet AZ1
  - 10.24.75.0/24 Private Subnet AZ1
  - 10.24.76.0/24 Private Subnet AZ1
  - 10.24.77.0/24 Private Subnet AZ1
  - 10.24.78.0/24 Unallocated
  - 10.24.79.0/24 Unallocated

10.24.80.0/21 - Extra VPC 1
  - 10.24.80.0/24 Public Subnet AZ1
  - 10.24.81.0/24 Public Subnet AZ2
  - 10.24.82.0/24 Private Subnet AZ1
  - 10.24.83.0/24 Private Subnet AZ1
  - 10.24.84.0/24 Database Subnet AZ1
  - 10.24.85.0/24 Database Subnet AZ1
  - 10.24.86.0/24 Unallocated
  - 10.24.87.0/24 Unallocated

10.24.88.0/21 - Extra VPC 2
  - 10.24.88.0/24 Public Subnet AZ1
  - 10.24.89.0/24 Public Subnet AZ2
  - 10.24.90.0/24 Private Subnet AZ1
  - 10.24.91.0/24 Private Subnet AZ1
  - 10.24.92.0/24 Database Subnet AZ1
  - 10.24.93.0/24 Database Subnet AZ1
  - 10.24.94.0/24 Unallocated
  - 10.24.95.0/24 Unallocated


10.24.96.0.0 - 10.24.255.255: Unallocated
