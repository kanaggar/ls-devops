import { Modal, Form, Input, Select, Checkbox, Tooltip } from "antd";
import { ConfigProps, IWorkflowConfig } from "../../types";
import { useApp } from "../../../hooks/provider";
import { tooltipContent } from "../../utils";
import ModalTitle from "./modalTitle";
import FormFieldWithTooltip from "../../formFieldWithTooltip";


type WorkFlowConfigProps = ConfigProps<IWorkflowConfig>;

const WorkFlowConfig = ({
  open,
  onCancel,
  config,
  onConfirm,
  disabled = false,
  isNewForm
}: WorkFlowConfigProps) => {
  const { user, workflowsDepartment, tasks } = useApp();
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
        <ModalTitle title= "Workflow Configuration"/>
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
          ["tasks"]:  config?.tasks
          ?.filter(task => task?.sk && config?.taskOrder?.includes(task?.sk))
          .sort((a, b) => (a.sk && b.sk) ? config?.taskOrder?.indexOf(a?.sk) - config?.taskOrder?.indexOf(b?.sk) : 0)
          .map(task => (JSON.stringify({"id":task.sk,"name":task.name}))) ?? [],
          ["fullOutput"]: config?.fullOutput ?? false,
        }}
      >
        <Form.Item
          name="name"
          label={
            <FormFieldWithTooltip
              formFieldName="Name"
              toolTipContent = {tooltipContent.newWorkflowName}
            ></FormFieldWithTooltip>
          }
          rules={[{ required: true, message: "Please enter a workflow name" }]}
        >
          <Input placeholder="Workflow Name" />
        </Form.Item>

        <Form.Item
          name="tasks"
          label={
            <FormFieldWithTooltip
              formFieldName="Tasks"
              toolTipContent = {tooltipContent.selectTaskForWorkFlow}
            ></FormFieldWithTooltip>
          }
          rules={[{ required: true, message: "Please enter a workflow name" }]}
        >
          <Select mode="multiple" placeholder="Please select task">
            {tasks &&
              tasks.filter(item => item.pk === user?.departments.filter( (item) => item.dpt === workflowsDepartment)[0]?.grp).map((value) => (
                <Select.Option key={value.sk} value={JSON.stringify({"id":value.sk,"name":value.name})}>
                  {value.name}
                </Select.Option>
              ))}
          </Select>
        </Form.Item>

        <Form.Item name="fullOutput" valuePropName="checked">
          <Checkbox>Full output</Checkbox>
          <FormFieldWithTooltip
              formFieldName=""
              toolTipContent = {tooltipContent.workflowOutput}
            ></FormFieldWithTooltip>
        </Form.Item>
      </Form>
    </Modal>
  );
};

export default WorkFlowConfig;
