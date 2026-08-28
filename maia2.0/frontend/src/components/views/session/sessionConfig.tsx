import { InformationCircleIcon } from "@heroicons/react/24/outline";
import { Modal, Form, Input, Select } from "antd";
import { useApp } from "../../../hooks/provider";
import { ISessionConfig } from "../../types";
import ModalTitle from "../builder/modalTitle";
import { Tooltip } from "antd";
import { tooltipContent } from "../../utils";
import FormFieldWithTooltip from "../../formFieldWithTooltip";

interface TaskConfigProps {
  open: boolean;
  onCancel: () => void;
  onConfirm: (values: ISessionConfig, isTouched: boolean) => void;
  disabled?: boolean;
}

const SessionConfig = ({
  open,
  onCancel,
  onConfirm,
  disabled = false,
}: TaskConfigProps) => {
  const { user, workFlows, workflowsDepartment } = useApp();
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
        <ModalTitle title= "New Session"/>
      }
      onOk={handleSubmit}
      onCancel={onCancel}
      open={open}
      okText="Submit"
      cancelText="Cancel"
      width={800}
      maskClosable={false}
      okButtonProps={{ disabled: disabled }}
      confirmLoading={disabled}
    >
      <Form
        form={form}
        layout="vertical"
        disabled={disabled}
        initialValues={{
          ["name"]: "",
          ["workflow"]: [],
        }}
      >
        <Form.Item
          name="name"
          label={
            <FormFieldWithTooltip
              formFieldName="Name"
              toolTipContent = {tooltipContent.newSessionName}
            ></FormFieldWithTooltip>
          }
          rules={[{ required: true, message: "Please enter a session name" }]}
        
        >
          <Input placeholder="Session Name" />
        </Form.Item>

        <Form.Item
          name="workflowId"
          label={
            <FormFieldWithTooltip
              formFieldName="WorkFlow"
              toolTipContent = {tooltipContent.selectWorkflowForSession}
            ></FormFieldWithTooltip>
          }
          rules={[{ required: true, message: "Please enter a task agent" }]}
        >
          <Select placeholder="Please select workflow">
            {workFlows &&
              workFlows.filter(item => item.pk === user?.departments.filter( (item) => item.dpt === workflowsDepartment)[0]?.grp).map((value) => (
                <Select.Option key={value.sk} value={value.sk}>
                  {value.name}
                </Select.Option>
              ))}
          </Select>
        </Form.Item>

      </Form>
    </Modal>
  );
};

export default SessionConfig;
