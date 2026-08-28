import { useEffect } from "react";
import { Modal, Tabs, TabsProps } from "antd";
import { useApp } from "../hooks/provider";


interface UserGuideProps {
  open: boolean;
  onCancel: () => void;
}

const ChatGuide = () => {
  return (
    <div>
      <div className="max-h-[800px] overflow-y-auto pr-4">
        <div className="mx-auto">
          <p className="mb-2 mt-2">
            <em>(Please note that some features may not be visible to you, as they are assigned based on user roles.)</em>
          </p>
          {/* Knowledge Base Section */}
          <div className="mb-8">
            <h2 className="text-xl font-semibold mb-2">Knowledge Base</h2>
            <p className="mb-4">There are two primary ways to use MAIA Chat:</p>

            {/* List of Primary Ways */}
            <ol className="list-decimal pl-8">
              <li className="mb-4">
                <p className="mb-2">
                  The default / basic case is to begin chatting as soon as you
                  log in / refresh the web browser. This allows you to interact
                  with an LLM without setting any knowledge/context of your own.
                </p>
              </li>
              <li>
                <p className="mb-2">
                  However, for doing anything more than basic work, you will
                  need to access the control panel. (If the control panel isn't visible, click on the “arrow /
                  twisty” icon on the top left corner)
                </p>
                <ol className="list-decimal pl-8">
                  <li className="mb-4">
                    <p className="mb-2">
                      To work with your own data / content, you would need to
                      create a “Document Knowledge Base”. This can be done like
                      so:
                    </p>
                    <ol className="list-decimal pl-8">
                      <li className="mb-2">
                        <p className="mb-1">
                          Under “Data Admin Panel”, click on “Create”, which
                          opens a popup with a form to enter a knowledge base
                          name (name of the document for referencing it later),
                        </p>
                      </li>
                      <li className="mb-2">
                        <p className="mb-1">
                          Select your department from the dropdown
                        </p>
                      </li>
                      <li className="mb-2">
                        <p className="mb-1">
                          Select/Drag & drop a file from your computer to
                          upload(PDF, doc, txt, xlsx, ppt formats are supported)
                        </p>
                      </li>
                      <li className="mb-2">
                        <p className="mb-1">
                          Keep the chunk size and overlap default (advanced
                          users can adjust these settings)
                        </p>
                      </li>
                      <li>
                        <p className="mb-1">Click create</p>
                      </li>
                    </ol>
                  </li>
                  <li>
                    <p className="mb-2">
                      Once your knowledge base (document) is uploaded or to work
                      with an existing document uploaded by a coworker, you can
                      select it from the “Knowledge Base” dropdown. This sets
                      the context of your chat to this document and any response
                      that is generated will be based on this document /
                      knowledge base.
                    </p>
                  </li>
                </ol>
              </li>
            </ol>

            {/* Viewing knowledge base files */}
            <div>
              <p>
                <b>View and download Knowledge base files</b>: A user can view and download the list of source files for a knowledge base.
              </p>
              <ol className="list-decimal pl-8">
                  <li className="mt-4">
                    <p className="mb-2">
                        Select a department from the 'Select department' dropdown.
                    </p>
                  </li>
                  <li className="">
                    <p className="mb-2">
                        Select a knowledge base.
                    </p>
                  </li>
                  <li className="">
                    <p className="mb-2">
                        This enables the button to view and download the files. (Situated below the 'Select a Knowledge base' dropdown)
                    </p>
                  </li>
              </ol>
            </div>
          </div>

          {/* Other Features Section */}
          <div className="mb-8">
            <h2 className="text-xl font-semibold mb-2">Other Features</h2>
            <ul>
              <li>
                <p className="mb-2">
                  <b>In Session File Upload: </b>Users can also upload files by
                  clicking the file attachment icon located within the chat box
                  area. This allows for quick interaction with their documents
                  without creating a permanent 'knowledge base'. These files
                  will be deleted as soon as the user navigates to other
                  features of MAIA or refreshes the page.
                </p>
              </li>
              <li>
                <p className="mb-2">
                  <b>Export: </b>Export Conversation button exports your prompt
                  and generated responses to a txt file
                </p>
              </li>
              <li>
                <p className="mb-2">
                  <b>Read aloud: </b>The Read Aloud feature allows you to listen to responses. Simply click the speaker icon next to each response to play it.
                </p>
              </li>
              <li>
                <p className="mb-2">
                  <b>Copy: </b>Generated responses can be copied using the copy
                  icon attached to each response.
                </p>
              </li>
              <li>
                <p className="mb-2">
                  <b>Regenerate: </b>Users can regenerate responses using the
                  regenerate icon attached to each response and navigate between
                  old and new responses using the arrows.
                </p>
              </li>
              <li>
                <p className="mb-2">
                  <b>Internet Search (Feature coming soon!): </b>Internet Search activates google
                  search in your chat, so your responses will include what the
                  tool finds on the internet (otherwise, responses are limited
                  to the pre-trained data the LLM has). This can be done with or
                  without setting your knowledge base context.
                  <br />
                  Note: Internet search will be disabled when using the
                  Knowledge Bases or In-Session File Upload features.{" "}
                </p>
              </li>
              <li>
                <p className="mb-2">
                  <b>Image Generation: </b> Image generation takes user query as input and generates an image using Stable diffusion (Stability AI SDXL 1.0) model. It is a text-to-image model for generating images.
                  Users can customize the parameters for image generation, such as size and style (e.g., 3D, Anime, Digital), through the advance settings. User can use image generation feature by clicking on the image generation checkbox present in the chat header section.
                  <br />
                  Note: If user selects image generation, the model will be automatically set to Stable Diffusion.
                </p>
              </li>
              <li>
                <p className="mb-2">
                  <b>Image Analysis: </b> Image Analysis is part of the Claude 3.5 Sonnet model which takes the image and user prompt as input and generates a responses for user query based on the image uploaded.
                  User can upload image by clicking the file attachment icon located within the chat box area. The uploaded image is not being saved, so the image info will be lost as soon as user closes the window.
                  <br />
                  Note: Image Analysis is supported by Claude 3.5 Sonnet model and GPT-4o only, so whenever user uploads an image in chat, the model will be reset to Claude 3.5 Sonnet automatically.
                </p>
              </li>
            </ul>
          </div>

          {/* Advanced Features Section */}
          <div>
            <h2 className="text-xl font-semibold mb-2">Advanced Settings</h2>
            <p className="mb-4">
              With advance settings feature, LLM models can be switched and
              other LLM settings can be adjusted via this panel. You may notice
              that different models provide varied responses to the same
              prompts. This variation is expected because each model operates
              differently.{" "}
            </p>
            <p>
              Users can also customize various parameters such as conversation style, temperature, top-k, top-p, and maximum length to tailor their experience. Hover over each setting for detailed descriptions.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
};

const WorkflowsGuide = () => {
  return (
    <div>
      <div className="max-h-[800px] overflow-y-auto pr-4">
        <div className="mx-auto">
        <div className="mb-8">
            <h2 className="text-xl font-semibold mb-2">Department Selection</h2>
            <p className="mb-4">
              Workflows information will be displayed based on the department selected, initially default department information will be displayed. User can change the department using the dropdown, changing the department will modify the department across the workflows.
            </p>
        </div>

          <div className="mb-8">
            <h2 className="text-xl font-semibold mb-2">Agent Creation</h2>
            <p className="mb-4">
              Agents are the virtual assistants that carry out tasks within your
              workflow. To create a new agent:
            </p>

            <ol className="list-decimal pl-8">
              <li className="mb-4">
                <p className="mb-2">Click the "Agents" tab.</p>
              </li>
              <li className="mb-4">
                <p className="mb-2">Click the "New Agent" button.</p>
              </li>
              <li>
                <p className="mb-2">
                  Define the following details in the agent configuration:
                </p>
                <ul className="list-decimal pl-8">
                  <li className="mb-4">
                    <p className="mb-2">
                      <strong>Name:</strong> A clear and descriptive name for
                      the agent (e.g., "Research Specialist").
                    </p>
                    <li className="mb-2">
                      <p className="mb-1">
                        <strong>Role:</strong> Explains the agent's function
                        within the workflow (e.g., "Gather information from web
                        sources").
                      </p>
                    </li>
                    <li className="mb-2">
                      <p className="mb-1">
                        <strong>Goal:</strong> Explains what the agent is
                        expected to achieve.
                      </p>
                    </li>
                    <li className="mb-2">
                      <p className="mb-1">
                        <strong>Backstory:</strong> Provides context for the
                        agent's role and goal, enhancing the interaction and
                        collaboration dynamics.
                      </p>
                    </li>
                    <li className="mb-2">
                      <p className="mb-1">
                        <strong>LLM:</strong> The large language model (LLM) the
                        agent uses for processing information. GPT-35 Turbo is
                        the default, but you can choose from other models (if
                        available).
                      </p>
                    </li>
                    {/* <li className="mb-2">
                        <p className="mb-1">
                          <strong>Tools:</strong> Skills or functions the agent possesses to perform tasks. These can involve simple searches, complex interactions, or teamwork with other agents. If no tool is selected, MATRIX will choose a relevant one for the use case.
                        </p>
                      </li> */}
                    <li>
                      <p className="mb-1">
                        <strong>Max Iterations (Optional):</strong> The maximum
                        number of attempts the agent can make before providing
                        its final response.
                      </p>
                    </li>
                    <li>
                      <p className="mb-1">
                        <strong>Allow Delegation (Optional):</strong> Whether
                        the agent can delegate tasks to other agents for a more
                        efficient workflow.
                      </p>
                    </li>
                  </li>
                </ul>
              </li>
              <li>
                <p className="mb-2">
                  Click "Submit" to create the agent. It will appear as a card
                  under the "Agents" section.
                </p>
              </li>
            </ol>
          </div>

          <div className="mb-8">
            <h2 className="text-xl font-semibold mb-2">Task Creation</h2>
            <p className="mb-4">
              Tasks are specific actions undertaken by agents within the
              workflow. To create a new task:
            </p>

            {/* List of Primary Ways */}
            <ol className="list-decimal pl-8">
              <li className="mb-4">
                <p className="mb-2">Click the "Tasks" tab.</p>
              </li>
              <li className="mb-4">
                <p className="mb-2">Click the "New Task" button.</p>
              </li>
              <li>
                <p className="mb-2">
                  Fill in the following details in the task configuration
                  window:
                </p>
                <ul className="list-decimal pl-8">
                  <li className="mb-4">
                    <p className="mb-2">
                      <strong>Name:</strong> A concise name for the task (e.g.,
                      "Research company financial").
                    </p>
                    <li className="mb-2">
                      <p className="mb-1">
                        <strong>Description:</strong> A clear explanation of
                        what the task entails.
                      </p>
                    </li>
                    <li className="mb-2">
                      <p className="mb-1">
                        <strong>Agent:</strong> Assign the task to a specific
                        agent from the available options. Only one agent can be
                        chosen per task.
                      </p>
                    </li>
                    <li className="mb-2">
                      <p className="mb-1">
                        <strong>Expected Outcome:</strong> A detailed definition
                        of the desired result from the task.
                      </p>
                    </li>
                    <li className="mb-2">
                      <p className="mb-1">
                        <strong>Tools (Optional):</strong> Specific functions
                        the agent can utilize to complete the task (e.g., web
                        search, data analysis). If no tool is chosen, MATRIX
                        will select one based on the context
                      </p>
                    </li>
                    <li>
                      <p className="mb-1">
                        <strong>Context (Optional):</strong> Other tasks whose
                        outputs will be used as context for this task.
                        Asynchronous tasks will be completed before their output
                        is used here.
                      </p>
                    </li>
                  </li>
                </ul>
              </li>
              <li>
                <p className="mb-2">
                  Executed Asynchronously (Optional): Check this box if the task
                  can run independently, allowing the workflow to proceed with
                  the next task without waiting for completion.
                </p>
              </li>
              <li>
                <p className="mb-2">
                  Click "Submit" to finalize the task. It will appear as a card
                  under the "Tasks" section.
                </p>
              </li>
            </ol>
          </div>

          <div className="mb-8">
            <h2 className="text-xl font-semibold mb-2">Workflow Creation</h2>
            <p className="mb-4">
              Workflows define the sequence of tasks your agents will execute.
              To create a new workflow:
            </p>

            <ol className="list-decimal pl-8">
              <li className="mb-4">
                <p className="mb-2">Click the "Workflows" tab.</p>
              </li>
              <li className="mb-4">
                <p className="mb-2">Click the "New Workflow" button.</p>
              </li>
              <li>
                <p className="mb-2">
                  Provide the following details in the workflow configuration
                  window:
                </p>
                <ul className="list-decimal pl-8">
                  <li className="mb-4">
                    <p className="mb-2">
                      <strong>Name:</strong> A clear and descriptive name for
                      the workflow (e.g., "Investment Research Workflow").
                    </p>
                    <li className="mb-2">
                      <p className="mb-1">
                        <strong>Tasks:</strong> Choose the tasks you want to
                        include in the workflow and define the order in which
                        they should be executed. Subsequent tasks will begin
                        after the previous one finishes.
                      </p>
                    </li>
                    <li className="mb-2">
                      <p className="mb-1">
                        <strong>Full Output (Optional):</strong> Select whether
                        you want the final output to include all task results or
                        just the final task's outcome.
                      </p>
                    </li>
                  </li>
                </ul>
              </li>
              <li>
                <p className="mb-2">
                  Click "Submit" to create the workflow card, which will appear
                  under the "Workflows" section.
                </p>
              </li>
            </ol>
          </div>

          <div className="mb-8">
            <h2 className="text-xl font-semibold mb-2">
              Creating and Running Sessions
            </h2>
            <p className="mb-4">
              Now you're ready to create a session and run your workflow. Please note that you can only execute those workflows created by you; for those created by others, you can view the output but not execute them. 
            </p>

            <ol className="list-decimal pl-8">
              <li className="mb-4">
                <p className="mb-2">Click the "Sessions" tab.</p>
              </li>
              <li className="mb-4">
                <p className="mb-2">Click the "New" button.</p>
              </li>
              <li>
                <p className="mb-2">
                  In the "New Session" window, provide the following details:
                </p>
                <ul className="list-decimal pl-8">
                  <li className="mb-4">
                    <p className="mb-2">
                      <strong>Name:</strong> A clear name for this session
                      (e.g., "Research for Client X").
                    </p>
                    <li className="mb-2">
                      <p className="mb-1">
                        <strong>Workflow:</strong> Select the specific workflow
                        you want to execute from the dropdown menu. You can only
                        choose one workflow per session.
                      </p>
                    </li>
                  </li>
                </ul>
              </li>
              <li>
                <p className="mb-2">Click "Submit" to create the session.</p>
              </li>
              {/* <li>
                  <p className="mb-2">
                  <strong>Submitting Details:</strong> If your workflow requires specific input from you, you'll see prompts to submit details before running the session. This might involve uploading files, entering keywords, or providing other relevant information.
                  </p>
              </li>  */}
              <li>
                <p className="mb-2">
                  <strong>Clicking "Execute":</strong> Once everything is set up
                  and any necessary details are submitted, click the "Run"
                  button to initiate the session.
                </p>
              </li>
              <li>
                <p className="mb-2">
                  <strong>Task Execution:</strong> Workflow will start executing
                  the tasks in your workflow according to the defined order.
                </p>
              </li>
              <li>
                <p className="mb-2">
                  <strong>Output Display:</strong> Upon completion, the task
                  outputs will be displayed within the session interface. You'll
                  see the results from each task, allowing you to review the
                  workflow's overall outcome.
                </p>
              </li>
            </ol>
          </div>
        </div>
      </div>
    </div>
  );
};

const items: TabsProps["items"] = [
  {
    key: "1",
    label: "Chat",
    children: ChatGuide(),
  },
];

const UserGuide = ({ open, onCancel }: UserGuideProps) => {
  const { user } = useApp();

  useEffect(() => {
    if (user?.workflows_enabled) {
      items.push({
        key: "2",
        label: "Workflows",
        children: WorkflowsGuide(),
      });
    }
  }, [user]);

  return (
    <Modal
      title="User Guide"
      open={open}
      onCancel={onCancel}
      width={1024}
      maskClosable={true}
      footer={[
        <button
          className="bg-accent text-white px-4 py-2 rounded"
          onClick={onCancel}
        >
          Close
        </button>,
      ]}
    >
      <Tabs defaultActiveKey="1" items={items} />
    </Modal>
  );
};

export default UserGuide;
