import { Modal, Form, Input, Select, Checkbox, Tooltip } from "antd";
import { ConfigProps, ITaskConfig } from "../../types";
import { useApp } from "../../../hooks/provider";
import ModalTitle from "./modalTitle";
import { tooltipContent } from "../../utils";
import FormFieldWithTooltip from "../../formFieldWithTooltip";


type TaskConfigProps = ConfigProps<ITaskConfig>;

const TaskConfig = ({
  open,
  onCancel,
  config,
  onConfirm,
  disabled = false,
  isNewForm
}: TaskConfigProps) => {
  const { user, workflowsDepartment, agents, tasks, tools } = useApp();
  const [form] = Form.useForm();

  const handleSubmit = () => {
    form
      .validateFields()
      .then((values) => {
        onConfirm(values, form.isFieldsTouched());
      })
      .catch((errorInfo) => {
        console.error("Validation failed:", errorInfo);
      });
  };

  return (
    <Modal
      title= {
        <ModalTitle title= "Task Configuration"/>
      }
      onOk={handleSubmit}
      onCancel={onCancel}
      open={open}
      okText="Submit"
      cancelText="Cancel"
      width={800}
      maskClosable={false}
      okButtonProps={{ style:{display: !isNewForm && !user?.departments.filter( (item) => item.dpt === workflowsDepartment)[0]?.isAdmin ? 'none' : 'inline-block'}, disabled: disabled || !user?.departments.filter( (item) => item.dpt === workflowsDepartment)[0]?.isAdmin }}
      confirmLoading={disabled}
    >
      <Form
        form={form}
        layout="vertical"
        disabled={disabled}
        initialValues={{
          ["name"]: config?.name ?? "",
          ["description"]: config?.description ?? "",
          ["agentId"]: config?.agent?.sk ?? "",
          ["agentName"]: config?.agent?.name ?? "",
          ["expectedOutput"]: config?.expectedOutput ?? "",
          ["context"]: config?.context ? config.context : [],
          ["tools"]: config
            ? (config?.tools || []).map((tool) => (JSON.stringify({"id":tool.sk,"name":tool.name})))
            : [],
          ["asyncExecution"]: config?.asyncExecution ?? false,
        }}
      >
        <Form.Item
          name="name"
          label={
            <FormFieldWithTooltip
              formFieldName="Name"
              toolTipContent = {tooltipContent.newTaskName}
            ></FormFieldWithTooltip>
          }
          rules={[{ required: true, message: "Please enter a agent name" }]}
        >
          <Input placeholder="Task Name" />
        </Form.Item>

        <Form.Item
          name="description"
          label={
            <FormFieldWithTooltip
              formFieldName="Description"
              toolTipContent = {tooltipContent.taskDescription}
            ></FormFieldWithTooltip>
          }
          rules={[
            { required: true, message: "Please enter a task description" },
          ]}
        >
          <Input.TextArea rows={4} placeholder="Task description" />
        </Form.Item>

        <Form.Item
          name="agentId"
          label={
            <FormFieldWithTooltip
              formFieldName="Agent"
              toolTipContent = {tooltipContent.selectAgentForTask}
            ></FormFieldWithTooltip>
          }
          rules={[{ required: true, message: "Please enter a task agent" }]}
        >
          <Select placeholder="Please select agent">
            {agents &&
              agents.filter(item => item.pk === user?.departments.filter( (item) => item.dpt === workflowsDepartment)[0]?.grp).map((value) => (
                <Select.Option key={value.sk} value={value.sk}>
                  {value.name}
                </Select.Option>
              ))}
          </Select>
        </Form.Item>

        <Form.Item
          name="expectedOutput"
          label={
            <FormFieldWithTooltip
              formFieldName="Expected Output"
              toolTipContent = {tooltipContent.expectedOutput}
            ></FormFieldWithTooltip>
          }
          rules={[
            { required: true, message: "Please enter a task expected output" },
          ]}
        >
          <Input.TextArea rows={4} placeholder="Task Expected Output" />
        </Form.Item>

        <Form.Item 
          name="tools"
          label={
            <FormFieldWithTooltip
              formFieldName="Tools"
              toolTipContent = {tooltipContent.selectTools}
            ></FormFieldWithTooltip>
          }
        >
          <Select mode="multiple" placeholder="Please select tool" >
            {(tools || []).map((value) => (
              <Select.Option key={value.sk} value={JSON.stringify({"id":value.sk,"name":value.name})}>
                {value.name}
              </Select.Option>
            ))}
          </Select>
        </Form.Item>

        <Form.Item
            label={
              <FormFieldWithTooltip
                formFieldName="Dependencies"
                toolTipContent = {tooltipContent.dependencies}
              ></FormFieldWithTooltip>
            }
            name="context"
          >
            <Select mode="multiple" placeholder="Please select dependency">
              {(tasks || []).map((value) => (
                <Select.Option key={value.sk} value={value.sk} disabled={config?.sk === value.sk}>
                  {value.name}
                </Select.Option>
              ))}
            </Select>
        </Form.Item>

        <Form.Item name="asyncExecution" valuePropName="checked">
          <Tooltip
            title={tooltipContent.executeAsynchronously}
            placement="bottom"
          >
            <Checkbox>Executed Asynchronously</Checkbox>
          </Tooltip>
        </Form.Item>
      </Form>
    </Modal>
  );
};

export default TaskConfig;
