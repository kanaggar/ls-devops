import { Modal, Form, Input, Checkbox, Slider, Select, Tooltip } from "antd";
import { ConfigProps, IAgentConfig } from "../../types";
import { useApp } from "../../../hooks/provider";
import { toTitleCase, tooltipContent } from "../../utils";
import ModalTitle from "./modalTitle";
import FormFieldWithTooltip from "../../formFieldWithTooltip";

type AgentsConfigProps = ConfigProps<IAgentConfig>;

const AgentsConfig = ({
  open,
  onCancel,
  config,
  onConfirm,
  disabled = false,
  llms,
  isNewForm
}: AgentsConfigProps) => {
  const { user, workflowsDepartment, llm, tools } = useApp();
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
      title={
        <ModalTitle title="Agent Configuration" />
      }
      onOk={handleSubmit}
      onCancel={onCancel}
      open={open}
      okText="Submit"
      cancelText="Cancel"
      width={800}
      maskClosable={false}
      okButtonProps={{ style: { display: !isNewForm && !user?.departments.filter( (item) => item.dpt === workflowsDepartment)[0]?.isAdmin ? 'none' : 'inline-block' }, disabled: disabled || !user?.departments.filter( (item) => item.dpt === workflowsDepartment)[0]?.isAdmin }}
      confirmLoading={disabled}
    >
      <Form
        form={form}
        layout="vertical"
        disabled={disabled}
        initialValues={{
          name: config?.name ?? "",
          role: config?.role ?? "",
          goal: config?.goal ?? "",
          backstory: config?.backstory ?? "",
          maxIter: config?.maxIter ?? 15,
          allowDelegation: config?.allowDelegation ?? true,
          llm: config?.llm ?? (llms && llms.length > 0 ? llms[0] : ""),
        }}
      >
        <Form.Item
          name="name"
          rules={[{ required: true, message: "Please enter a agent name" }]}
          label={
            <FormFieldWithTooltip
              formFieldName="Name"
              toolTipContent = {tooltipContent.newAgentName}
            ></FormFieldWithTooltip>
          }
        >
          <Input placeholder="Agent Name" />
        </Form.Item>

        <Form.Item
          name="role"
          label={
            <FormFieldWithTooltip
              formFieldName="Role"
              toolTipContent = {tooltipContent.agentRole}
            ></FormFieldWithTooltip>
          }
          rules={[{ required: true, message: "Please enter a agent role" }]}
        >
          <Input placeholder="Agent Role" />
        </Form.Item>

        <Form.Item
          name="goal"
          label={
            <FormFieldWithTooltip
              formFieldName="Goal"
              toolTipContent = {tooltipContent.agentGoal}
            ></FormFieldWithTooltip>
          }
          rules={[{ required: true, message: "Please enter a agent goal" }]}
        >
          <Input placeholder="Agent Goal" />
        </Form.Item>

        <Form.Item
          name="backstory"
          label={
            <FormFieldWithTooltip
              formFieldName="Backstory"
              toolTipContent = {tooltipContent.backStory}
            ></FormFieldWithTooltip>
          }
          rules={[
            { required: true, message: "Please enter a agent backstory" },
          ]}
        >
          <Input.TextArea rows={4} placeholder="Agent Backstory" />
        </Form.Item>

        {llms && llms.length > 0 && (
          <Form.Item 
            name="llm"
            label={
              <FormFieldWithTooltip
                formFieldName="LLM"
                toolTipContent = {tooltipContent.selectLLM}
              ></FormFieldWithTooltip>
            }
          >
            <Select>
              {llms.map((value) => (
                <Select.Option key={value} value={value}>
                  {toTitleCase(value)}
                </Select.Option>
              ))}
            </Select>
          </Form.Item>
        )}

        <Form.Item 
          name="maxIter" 
          label={
            <FormFieldWithTooltip
              formFieldName="Max Iterations"
              toolTipContent = {tooltipContent.maxIteration}
            ></FormFieldWithTooltip>
          }
        >
          <Slider min={1} max={30} />
        </Form.Item>

        <Form.Item name="allowDelegation" valuePropName="checked">
          <Tooltip
            title={tooltipContent.allowDelegation}
            placement="bottom"
          >
            <Checkbox>Allow Delegation</Checkbox>
          </Tooltip>
        </Form.Item>
      </Form>
    </Modal>
  );
};

export default AgentsConfig;
