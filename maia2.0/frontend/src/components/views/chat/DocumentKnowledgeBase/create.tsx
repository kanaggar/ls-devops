import {
  useEffect,
  useState,
} from "react";
import {
  Checkbox,
  CheckboxProps,
  Form,
  Input,
  Modal,
  Radio,
  Slider,
  SliderSingleProps,
  Space,
  Tooltip,
  UploadFile,
  message
} from "antd";
import Dragger from "antd/es/upload/Dragger";
import {
  InboxOutlined,
  InfoCircleOutlined
} from "@ant-design/icons";
import { useCurrentSettings } from "../../../../hooks/ChatContextProvider";
import { fetchJSON, getMaiaServerUrl } from "../../../utils";
import { InformationCircleIcon } from "@heroicons/react/24/outline";
import { useApp } from "../../../../hooks/provider";
import ModalTitle from "../../builder/modalTitle";

type ValidateStatus = "success" | "warning" | "error" | "validating";

export interface KnowledgeBase {
  name: string;
  department: string;
  chunkSize: number;
  chunkOverlap: number;
}

interface CreateProps {
  open: boolean;
  onCancel: () => void;
  onConfirm: (values: any) => void;
  disabled?: boolean;
}

const chunkSizeMarks: SliderSingleProps["marks"] = {
  1: "1",
  3000: "3000",
};

const chunkOverlapMarks: SliderSingleProps["marks"] = {
  1: "1",
  500: "500",
};

const maxFileSize = 200 * 1024 * 1024; // 200 MB in bytes

const CreateKnowledgeBaseModal = ({
  open,
  onCancel,
  onConfirm,
}: CreateProps) => {
  const [form] = Form.useForm();
  const [fileList, setFileList] = useState<UploadFile[]>([]);
  const [preSignedUrl, setPreSignedUrl] = useState("");
  const [isCreating, setIsCreating] = useState(false);
  const [knowledgeBaseOptions, setKnowledgeBaseOptions] = useState<Array<Record<string, any>>>([]);
  const [documentContext, setDocumentContext] = useState<
    "document" | "internet"
  >("document");
  const { currentKnowledgeBase, setCurrentKnowledgeBase } =
    useCurrentSettings();

  const { user, chatDepartment } = useApp();

  const [sessionID, setSessionID] = useState<string>("");
  const [ocrChecked, setOcrChecked] = useState<boolean>(false);
  const [defaultCheckboxChecked, setDefaultCheckboxChecked] = useState<boolean>(false);
  const [selectedDepartment, setSelectedDepartment] = useState<any>();
  const [validateStatus, setValidateStatus] = useState<ValidateStatus | "">("");
  const [errorMessage, setErrorMessage] = useState<string>("");
  const [lastValidateText, setLastValidateText] = useState<string>("");

  const serverUrl = getMaiaServerUrl();
  const presignedUrl = `${serverUrl}/presigned-url`;
  const createUploadRecordUrl = `${serverUrl}/sessions`;
  const knowledgeBaseUrl = `${serverUrl}/knowledge-base`;
  const validateIndexUrl = `${serverUrl}/validate-index`;

  useEffect(() => {
    if (currentKnowledgeBase && user?.departments) {
      setKnowledgeBaseOptions(user.departments.map((item, index) => ({
        index: index + 1,
        ...item,
      })));
    }
  }, [currentKnowledgeBase]);

  const handleFileChange = (e: any) => {
    let files = Array.isArray(e) ? e : e && e.fileList;
    files = files.filter((file: File) => {
      if (file.size > maxFileSize) {
        message.error(`${file.name} exceeds the 200 MB limit.`);
        return false;
      }
      return true;
    });

    setFileList(files);

    return files;
  };

  const fetchSignedUrl = async (file: UploadFile, values: any) => {
    const payLoad = {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        userId: user?.user_info.id,
        group: user?.departments.find( dept => dept.dpt === chatDepartment)?.grp,
        knowledgeBaseName: values.name,
        fileName: file.name,
        contentType: file.type,
        category: "knowledge-base",
        scope: 'upload'
      }),
    };

    let signedUrl = "";

    const onSuccess = async (data: any) => {
      signedUrl = data;
      setPreSignedUrl(data);
    };

    const onError = (err: any) => {
      message.error(err.message);
      setIsCreating(false);
    };

    await fetchJSON(presignedUrl, payLoad, onSuccess, onError);
    return signedUrl;
  };

  const uploadFileToS3 = async (file: UploadFile, signedUrl: any) => {
    try {
      const response = await fetch(signedUrl.presigned_url, {
        method: "PUT",
        body: file.originFileObj,
      });
      if (!response.ok) {
        throw new Error("Failed to upload file.");
      }
      return response;
    } catch (error) {
      setIsCreating(false);
      message.error(`Failed to upload file ${file.name}.`);
      throw error;
    }
  };

  const createSession = async () => {
    const values = form.getFieldsValue();
    const payLoad = {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        userId: user?.user_info.id,
        department: chatDepartment,
        group: user?.departments.find(dept => dept.dpt === chatDepartment)?.grp,
        category: "knowledge-base",
        knowledgeBaseName: values.name,
        references:
          documentContext === "document"
            ? fileList.map((file) => file.name)
            : [values.url],
      }),
    };
    const onSuccess = (data: any) => {
      setSessionID(data.id);
    };
    const onError = (err: any) => {
      message.error(err.message);
      setIsCreating(false);
    };
    fetchJSON(createUploadRecordUrl, payLoad, onSuccess, onError);
  };
  
  useEffect(() => {
    const uploadFiles = async () => {
      if (sessionID) {
        let signedUrl = "";
        if (documentContext === "document") {
          const uploadPromises = fileList.map(async (file) => {
            signedUrl = await fetchSignedUrl(file, form.getFieldsValue());
            await uploadFileToS3(file, signedUrl);
          });
          await Promise.all(uploadPromises);
        }
        callParent(signedUrl);
      }
    };
    uploadFiles();
  }, [sessionID]);

  const handleUpload = async () => {
    setIsCreating(true);
    createSession();
  };

  const callParent = async (preSignedUrl: string) => {
    const formValues = form.getFieldsValue();
    const values = {
      signedUrl: preSignedUrl,
      sessionID: sessionID,
      documentContext: documentContext,
      ocrChecked: ocrChecked,
      defaultChecked: defaultCheckboxChecked,
      uploadRecordUrl: createUploadRecordUrl,
      knowledgeBaseUrl: knowledgeBaseUrl,
      formValues: formValues,
      fileName: fileList.map((file) => file.name),
    };
    onConfirm(values);
  };

  const handleSubmit = () => {
    form
      .validateFields()
      .then((values) => {
        if (validateStatus !== "success") {
          form.setFields([
            {
              name: "name",
              errors: ["Please enter a valid Knowledge Base Name."],
            },
          ]);
          return;
        }
        handleUpload();
      })
      .catch((errorInfo) => {
        console.error("Validation failed:", errorInfo);
      });
  };

  const onOcrChange: CheckboxProps["onChange"] = (e) => {
    setOcrChecked(e.target.checked);
  };

  const onDefaultCheckboxChange: CheckboxProps["onChange"] = (e) => {
    setDefaultCheckboxChecked(e.target.checked);
  };

  const knowledgeBaseValidation = () => {
    const nameValue = form.getFieldValue("name");
    if (nameValue === "" || nameValue === lastValidateText) {
      return;
    }
    const url = `${validateIndexUrl}?idxName=${nameValue}`;
    setValidateStatus("validating");
    setErrorMessage("");
    setLastValidateText(nameValue);
    const payLoad = {
      method: "GET",
      headers: {
        "Content-Type": "application/json",
      },
    };

    const onSuccess = (data: any) => {
      if (data) {
        if (data.exist) {
          setValidateStatus("error");
          setErrorMessage("Please enter a Unique knowledge base name");
        } else {
          setValidateStatus("success");
          setErrorMessage("");
        }
      } else {
        message.error(data.message);
        setValidateStatus("");
        setErrorMessage("");
      }
    };
    const onError = (err: any) => {
      message.error(err.message);
      setValidateStatus("");
      setErrorMessage("");
    };
    fetchJSON(url, payLoad, onSuccess, onError);
  };

  const isOCRDisabled = (fileList: any) => {
    return !(
      fileList.length > 0 &&
      fileList.every(
        (file: any) =>
          file.type &&
          (file.type === "application/pdf" || file.type.startsWith("image/"))
      )
    );
  };

  return (
    <>
      <Modal
         title={
          <ModalTitle title="Create a Document Knowledge Base" isChatService={true} />
        }
        onOk={handleSubmit}
        onCancel={onCancel}
        open={open}
        okText="Create"
        cancelText="Cancel"
        width={800}
        maskClosable={false}
        okButtonProps={{ disabled: isCreating }}
        cancelButtonProps={{ disabled: isCreating }}
        closable={false}
        confirmLoading={isCreating}
      >
        <Form
          form={form}
          layout="vertical"
          disabled={isCreating}
          initialValues={{
            name: "",
            department: [],
            chunkSize: 1000,
            chunkOverlap: 200,
          }}
        >
          {user?.kb_internet_search_enabled && (
            <Space className="mb-5">
              <Radio.Group
                value={documentContext}
                buttonStyle="solid"
                onChange={(e) => {
                  setDocumentContext(e.target.value);
                  setFileList([]);
                  setOcrChecked(false);
                }}
              >
                <Radio.Button value="document">Document</Radio.Button>
                <Radio.Button value="internet">Internet Search</Radio.Button>
              </Radio.Group>
            </Space>
          )}
          <Form.Item
            name="name"
            label="Name"
            rules={[
              { required: true, message: "Please enter a Knowledge Base Name" },
            ]}
            hasFeedback
            validateStatus={validateStatus}
            help={errorMessage || null}
          >
            <Input
              placeholder="Knowledge Base Name"
              onBlur={knowledgeBaseValidation}
              autoComplete="off"
              disabled={validateStatus === "validating" ? true : false}
            />
          </Form.Item>

          {documentContext === "document" && chatDepartment && user?.departments.find(dept => dept.dpt === chatDepartment)?.grp_kb === "HR" && (<Checkbox
            onChange={onDefaultCheckboxChange}
            checked={defaultCheckboxChecked}
            className="my-2"
          >
            Default
            <Tooltip
              title={
                <span style={{ whiteSpace: "pre-line" }}>{"Mark this knowledge base as default"}</span>
              }
              className="w-5 ml-1 mb-1 h-5 cursor-pointer inline-block opacity-50"
            >
              <InformationCircleIcon />
            </Tooltip>
          </Checkbox>)}

          {documentContext === "document" && (
            <>
              <Form.Item
                name="document"
                label="Documents"
                rules={[
                  { required: true, message: "Please upload the document" },
                ]}
                className="mb-0"
                valuePropName="fileList"
                getValueFromEvent={handleFileChange}
              >
                <Dragger
                  multiple={true}
                  accept={!ocrChecked ? "" : ".pdf, .jpg, .jpeg, .png, .gif"}
                  beforeUpload={() => false}
                >
                  <p className="ant-upload-drag-icon">
                    <InboxOutlined />
                  </p>
                  <p className="ant-upload-text">
                    Click or drag file to this area to upload
                  </p>
                  <p className="ant-upload-hint">
                    Support for multiple uploads.{" "}
                    {ocrChecked && "Only allow pdf and image files."}
                    Limit 200MB per file.
                  </p>
                </Dragger>
              </Form.Item>
              <Checkbox
                onChange={onOcrChange}
                checked={ocrChecked}
                disabled={isOCRDisabled(fileList)}
                className="my-2"
              >
                OCR
                <Tooltip
                  title={
                    <span style={{ whiteSpace: "pre-line" }}>{"Extracts text from image if the uploaded document(s) contains images."}</span>
                  }
                  className="w-5 ml-1 mb-1 h-5 cursor-pointer inline-block opacity-50"
                >
                  <InformationCircleIcon />
                </Tooltip>
              </Checkbox>
            </>
          )}

          {documentContext === "internet" && (
            <Form.Item
              name="url"
              label="URL(s)"
              rules={[
                {
                  required: true,
                  message: "Please enter a Knowledge Base Url",
                },
              ]}
            >
              <Input
                placeholder="Eg: https://example1.com; https://example2.com"
                suffix={
                  <Tooltip
                    title={
                      <span style={{ whiteSpace: "pre-line" }}>{"You can enter multiple URLs separated by semicolon(;).\n\nEg: https://example1.com; https://example2.com"}</span>
                    }
                  >
                    <InfoCircleOutlined></InfoCircleOutlined>
                  </Tooltip>
                }
              />
            </Form.Item>
          )}
          <Form.Item
            name="chunkSize"
            label={
              <span>
                Chunk Size
                <Tooltip
                  title={
                    <span style={{ whiteSpace: "pre-line" }}>{"Maximum number of characters that a chunk can contain.\n\nHigher Value -> Fewer chunks created.\n\nSmaller Value -> More chunks created."}</span>
                  }
                  className="w-5 ml-1 mb-1 h-5 cursor-pointer inline-block opacity-50"
                >
                  <InformationCircleIcon />
                </Tooltip>
              </span>
            }
          >
            <Slider min={1} max={3000} marks={chunkSizeMarks} />
          </Form.Item>

          <Form.Item
            name="chunkOverlap"
            label={
              <span>
                Chunk Overlap
                <Tooltip
                  title={
                    <span style={{ whiteSpace: "pre-line" }}>{"Number of characters that should overlap between two adjacent chunks.\n\nHigher Value -> More chunks sharing common characters.\n\nSmaller Value -> Fewer chunks sharing common characters."}</span>
                  }
                  className="w-5 ml-1 mb-1 h-5 cursor-pointer inline-block opacity-50"
                >
                  <InformationCircleIcon />
                </Tooltip>
              </span>
            }
          >
            <Slider min={1} max={500} marks={chunkOverlapMarks} />
          </Form.Item>
        </Form>
      </Modal>
    </>
  );
};

export default CreateKnowledgeBaseModal;