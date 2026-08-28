# MAIA :: Multifunctional AI Assistant

MAIA, short for Multi-functional AI Assistant, is an application that consists of AI-powered chatbot and workflows. The Chatbot is developed using python, langchain, and react. This modern tool is designed to equip businesses with a multitude of features, enabling enhanced productivity, optimizing business process, and seamless access to complex and lengthy documentation. The workflows enables the creation of intelligent agents capable of performing various tasks by interacting with each other. Each agent can possess distinct intelligence depending on the tool selected for its development. The workflow feature allows these agents to communicate with each other once the required prompts and tasks are configured.

## Development Requirements

- Python 3.11
- Pip

## Run the App Locally

Follow these steps to run the application locally:

- To run the app locally add environment variables in a .env file at root and then
- Set the environment variable:

  - `REGION`: Region Name Where S3 Is Present
  - `CONFIG_TABLE` : DynamoDB Table Name
  - `PLATFORM` : aws or azure

Before running the application, please note the following:

### Running the Application

1. **Start the Workflow Server**:

   - Navigate to the "backend" directory:
     ```sh
     cd backend
     ```
   - Navigate to the "app" directory within "backend":
     ```sh
     cd app
     ```
   - Navigate to the "matrix" directory within "app":
     ```sh
     cd matrix
     ```
   - Run the following script:
     ```sh
     sh dev_start.sh
     ```

2. **Start the Chatbot Server**:

   - Navigate to the "backend" directory:
     ```sh
     cd backend
     ```
   - Navigate to the "app" directory within "backend":
     ```sh
     cd app
     ```
   - Navigate to the "maia" directory within "app":
     ```sh
     cd maia
     ```
   - Run the following script:
     ```sh
     sh dev_start.sh
     ```
3. **Temporary Local Setup** (for both servers):

   - Navigate to the `backend/app/maia` directory for Chatbot server.
   - Navigate to the `backend/app/matrix` directory for Workflows server.
   - Open the `main.py` file.
   - Comment out the following line to bypass token authentication:
     ```python
     # application.add_middleware(TokenAuthMiddleware, excluded_paths=["/"])
     ```
   - Save the file and proceed with the normal server startup process.

3. **Start a New Shell and Run the Frontend Server for Workflow/Chatbot**:
   - Ensure you have Node.js version >= 18.0.0 installed.
   - Ensure you have a `.env.localDev` file in the `frontend` directory, which contains:
     - `VITE_WORKFLOWS_URL`: The URL for the Workflow services.
     - `VITE_CHAT_URL`: The URL for the Chatbot services.
     - `VITE_REDIRECT_URL`: The URL to redirect to "Unauthorized" page.
     - `VITE_USER_DETAILS`: JSON string containing user details and configuration.
       - `user_info`: Contains `email`, `name`, and `id` of the user.
       - `client_app_config`: Configuration for the client application, including `primary_title` and `secondary_title`.
       - `groups`: List of user groups.
       - `admin`: Boolean indicating if the user has admin privileges.
       - `validUser`: Boolean indicating if the user is valid.
       - `adminGrp`: List of groups that admin belong to.
       - `departments`: List of departments the user belongs to.
       - `workflows_enabled`: Boolean indicating if workflows are enabled.
       - `isAdvancedUser`: Boolean indicating if the user is an advanced user.
       - `image_generation_enabled`: Boolean indicating if image generation is enabled.
   - Navigate to the "frontend" directory:
     ```sh
     cd frontend
     ```
   - Install the necessary dependencies:
     ```sh
     npm install
     ```
   - Run the development server:
     ```sh
     npm run dev
     ```

# Deployment

## Backend Deployment

### Push Image to ECR

1. Navigate to the `/backend` folder from the root directory of the project using the terminal.
2. Sign in to your AWS access portal.
3. Go to your AWS account and click on access keys.
4. Copy Option 1: Set AWS environment variables and paste it into your terminal.
5. After completing the above steps, run the following command:

   ```bash
   aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin <REPLACE_WITH_AWS_ECR_URI>
   ```

6. Ensure that Docker is installed on your system and execute the following commands:

For Chatbot:

    ```bash
    docker build -t maia .
    docker tag maia:latest <REPLACE_WITH_AWS_ECR_URI>/maia:latest
    docker push <REPLACE_WITH_AWS_ECR_URI>/maia:latest
     ```

For Workflows:

    ```bash
    docker build -t matrix .
    docker tag matrix:latest <REPLACE_WITH_AWS_ECR_URI>/matrix:latest
    docker push <REPLACE_WITH_AWS_ECR_URI>/matrix:latest
    ```

### Deploy Backend from ECR to ECS

1. In the AWS access portal, navigate to the ECS service and then to your ECS cluster.
2. Under the services tab, navigate to the services.
3. Click on the "Update Service" button in the top right corner of your window.
4. Check the box for "Force New Deployment".
5. Select the latest revision.
6. Scroll to the bottom of the page and hit "Update".

## Frontend Deployment

1. Open your terminal and navigate to the `/frontend` directory from the root directory of the project.
2. Run the following command in the terminal:

- In case of development (Bypasses OKTA Integration):

  ```bash
  npm run build:dev
  ```

- In case of non production (With OKTA Integration):

  ```bash
  npm run build:nonprod
  ```

- In case of production (With OKTA Integration):

  ```bash
  npm run build:prod
  ```

3. After running this command, a `dist` folder will be created in your frontend root directory.
4. In the AWS access portal, navigate to the S3 service.
5. Search for the bucket you want to dump frontend build files into.
6. Click on the bucket and delete all the files present in the bucket.
7. Click on the "Upload" button and upload files from the `dist` folder in your frontend root directory.
8. Ensure to upload the files in the same file structure present in the `dist` folder.
9. After this, navigate to the CloudFront service in your AWS access portal.
10. Click on the distribution you have deployed.
11. Click on the "Invalidations" tab and create a new invalidation, setting the object path as `/*`.

## Frontend logo customization steps

1. Navigate to /frontend/public folder
2. Replace the logo.svg with the same file name as logo and extension as .svg
3. Make sure the height and width are both 48px.
4. favicon.ico file can also be replaced with your custom favicon.ico

# Backend Tool Development Guidelines

## Changes Required to be Done in the Backend

### Step 1: Ensure Tool Development and Testing

1. Make sure the tool is a Python (.py) file and is thoroughly tested.

### Step 2: Tool Integration

1. Clone the Matrix GitHub repository and create a branch from the main branch.
2. Navigate to `backend/app/matrix/tools` and create a subfolder.
3. Write your tool under the subfolder with the appropriate tool name.

### Step 3: Tool Configuration

1. In the same subfolder, create a JSON file with the appropriate tool name which contains all the metadata about the tool.
2. Fill in the following details:
   - If your tool requires a file upload or a form field that needs to be filled by the user, then in the parameters, add another object called `dynamic_parameters`.
   - Add the parameters required for your tool as key-value pairs and ensure you take the same parameters with the same name in your tool function.

### Step 4: Example JSON for Tool Configuration

Example JSON for a PDF upload and read tool:

```json
{
  "name": "PDFFileReadTool",
  "description": "A tool that can be used to read a file's content.",
  "parameters": {
    "dynamic_parameters": [
      {
        "key": "file_path",
        "type": "upload",
        "value": "",
        "name": "Invoice"
      }
    ]
  },
  "createdBy": "admin"
}
```

## Health Endpoints

- **Chatbot**: `/`
- **Workflows**: `/health`

## Model Configurations

- If any additional models are needed to be added, make sure to update the DynamoDB table with all the model configurations.
- **Azure Model Config Settings**:
  1. Store the client ID, client secret, and tenant ID in the secrets manager. These values will be automatically retrieved when the app loads.
  2. App uses `ClientSecretCredential()` method from Azure to initialize credentials and obtain a token.
  3. App uses `DefaultAzureCredential()` method for loading credentials if the app is deployed in Azure.

# Deployment Checklist:

1. Pull the latest changes from git.
2. Follow steps in [Backend deployment](#backend-deployment) to push image to ECR and Deploy Backend from ECR to ECS.
3. Follow steps in [Frontend deployment](#frontend-deployment) to Deploy Frontend and, if necessary, follow Frontend logo customization steps.
4. Ensure all the necessary variables are present in secrets manager and as well as dynamodb config table. If anything is missing, try to add the respective values and update the respective ECS service by forcing a new deployment.
   Below is the list of secrets variables for reference:

```
- google-api-key
- google-cse-id
- okta-client-id
- okta-client-secret
- azure_client_secret
- azure-formrecognizer-key
- cgs-db
- azure_client_id
- azure_tenant_id
```

5. Enable all the required LLM models in AWS account and Azure.

# User groups in UI

1. Retrieve department and group information from the user token.
2. All workflows will be associated with specific OKTA groups.
3. The Workflows tab is enabled only if the group assigned to the user has access to workflows.
4. Workflow artifacts are displayed based on the department selected from the dropdown in the workflows UI.
5. The creation of workflow artifacts is restricted to users who are members of the relevant admin group, but anyone in the group may create and execute a session.
6. The assignment of workflow artifacts to a group is determined by the department selected by the user in the dropdown.
7. Tools remain accessible across all departments, as they are reusable. However, other workflow artifacts are specific to the selected department.
8. Each record in the DynamoDB group table follows this structure:

```
{
 "grp": "maiadev-genii",
 "dpt": "Genii",
 "grp-access": [
  "workflows",
  "chat"
 ],
 "grp-da": "maiadev-genii-da"
}
```

9. The `grp-access` field outlines the services that the user group has access to.

# Features: Presets & Custom, Speak Aloud and Stop Streaming

- **Presets & Custom:**- The UI offers two types of LLM parameter configurations: `Presets` and `Custom`.
  - **Presets:** Three predefined configurations are available:
    1. More Creative:
        ```
          max_tokens: 1024
          temperature: 0.7
          top_p: 0.8
        ```
    2. More Balanced:
        ```
          max_tokens: 1024
          temperature: 0.5
          top_p: 0.5
        ```
    3. More Precise:
        ```
          max_tokens: 1024
          temperature: 0.2
          top_p: 0.1
        ```
  - **Custom**: Users can manually adjust the parameters according to their preferences.
- **Speak Aloud:** A speaker icon is available for all responses in the chat, enabling text-to-speech functionality. Users can listen to responses, and a stop feature is included to halt speech playback.
  - This feature leverages the browser’s SpeechSynthesis API: [SpeechSynthesis API Documentation](https://developer.mozilla.org/en-US/docs/Web/API/SpeechSynthesis)
- **Stop Streaming:** The send icon in the chat container is replaced by a pause icon, allowing users to stop the LLM response stream. This stops the response on the UI side only, while the API call is also canceled from the UI.
