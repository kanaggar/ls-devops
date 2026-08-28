import { Button, Progress, UploadFile, message } from "antd";
import Dragger from "antd/es/upload/Dragger";
import { useEffect, useState } from "react";
import { useApp } from "../../../../hooks/provider";
import { fetchJSON, getServerUrl } from "../../../utils";
import { InboxOutlined } from "@ant-design/icons";
import { DocumentTextIcon, TrashIcon } from "@heroicons/react/24/outline";

interface CustomRequestOptions {
  onProgress: (event: { percent: number }) => void;
  onSuccess: (response: string) => void;
  onError: (error: string) => void;
  file: UploadFile;
}

interface Props {
  setPath: (values: string) => void;
  onDeleteFile: (value: string) => void;
  taskId: string;
}

const UploadTool = ({ setPath, onDeleteFile, taskId }: Props) => {
  const { currentSession, user } = useApp();
  const serverUrl = getServerUrl();
  const signedUrl = `${serverUrl}/generate-presigned-url`;
  const deleteUrl = `${serverUrl}/delete-resource`;
  const getResourceURL = `${serverUrl}/get-resource`;
  const [fileList, setFileList] = useState<UploadFile[]>([]);
  const [loadingFileUid, setLoadingFileUid] = useState<string | null>(null);

  const handleBeforeUpload = (file: File): boolean | Promise<void> => {
    const supportedFileTypes = [
      "text/plain",
      "text/vtt",
      "application/msword",
      "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
      "application/pdf",
      "text/csv",
      "application/vnd.openxmlformats-officedocument.presentationml.presentation",
      "application/xml",
      "text/xml",
    ];
    if (!supportedFileTypes.includes(file.type)) {
      message.error("You can upload only txt/vtt/docx/doc/pdf files!");
      return false;
    }
    return true;
  };

  useEffect(() => {
    if (currentSession && currentSession.sk) {
      const payLoad = {
        method: "GET",
        headers: {
          Accept: "application/json",
          "Content-Type": "application/json",
        },
      };

      const params = new URLSearchParams({
        department: currentSession?.pk || "",
        userId: currentSession?.userId,
        sessionId: currentSession?.sk,
        taskId: taskId,
        scope: "input",
      });

      const onSuccess = (data: any) => {
        if (data) {
          const files = data.files.map((file: any) => {
            return {
              name: file.FileName,
              path: file.FilePath,
              status: "done",
              percent: 100,
            };
          });
          files.forEach((item: { path: string }) => setPath(item.path));
          setFileList(files);
        } else {
          message.error(data.message);
        }
      };
      const onError = (err: any) => {
        message.error(err.message);
      };

      fetchJSON(`${getResourceURL}?${params}`, payLoad, onSuccess, onError);
    }
  }, [currentSession]);

  const updateFileProgress = (file: UploadFile, percent: number) => {
    setFileList((prevFileList) =>
      prevFileList.map((f) => (f.uid === file.uid ? { ...f, percent } : f))
    );
  };

  const uploadToS3 = async (
    files: any,
    url: any,
    options: CustomRequestOptions,
    s3FilePath: string
  ) => {
    const { onProgress, onError, onSuccess } = options;
    try {
      const xhr = new XMLHttpRequest();
      xhr.open("PUT", url, true);

      xhr.upload.onprogress = (event: ProgressEvent) => {
        if (event.lengthComputable) {
          const percent = Math.round((event.loaded / event.total) * 100);
          onProgress({ percent });
          updateFileProgress(files, percent);
        }
      };

      xhr.onload = () => {
        if (xhr.status === 200) {
          onSuccess("Ok");
          message.success(`${files.name} file uploaded successfully.`);
          setPath(s3FilePath);
        } else {
          throw new Error("Upload failed");
        }
      };

      xhr.onerror = () => {
        onError("Error");
        message.error("Upload failed.");
      };

      xhr.send(files);
    } catch (err) {
      onError("Error");
      message.error("Upload failed.");
    }
  };

  const customRequest = async (options: any): Promise<void> => {
    const { file } = options;

    const payLoad = {
      method: "POST",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        fileName: file.name,
        sessionId: currentSession?.sk,
        fileType: file.type,
        userId: user?.user_info.id,
        department: currentSession?.pk || "",
        taskId: taskId
      }),
    };

    const onSuccess = (data: any) => {
      if (data) {
        uploadToS3(file, data.presigned_url, options, data.file_path);
      } else {
        message.error(data.message);
      }
    };
    const onError = (err: any) => {
      message.error(err.message);
    };
    fetchJSON(signedUrl, payLoad, onSuccess, onError);
  };

  const onRemoveFile = async (file: UploadFile) => {
    setLoadingFileUid(file.uid);
    const payLoad = {
      method: "DELETE",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        fileName: file.name,
        sessionId: currentSession?.sk,
        scope: "input",
        userId: user?.user_info.id,
        department: currentSession?.pk || "",
        taskId: taskId
      }),
    };

    const onSuccess = (data: any) => {
      if (data) {
        message.success(`${file.name} file removed successfully.`);
        setFileList(fileList.filter((f) => f.uid !== file.uid));
        onDeleteFile(file.name);
      } else {
        message.error(data.message);
      }
    };
    const onError = (err: any) => {
      message.error(err.message);
    };
    fetchJSON(deleteUrl, payLoad, onSuccess, onError);
  };

  const FileItem = (file: any) => {
    return (
      <div
        key={file.uid}
        className="flex items-center p-2 bg-blue-200/[.2] rounded my-2"
      >
        <div className="flex-1 flex items-center gap-2">
          <DocumentTextIcon className="size-5" />
          <span>{file.name}</span>
        </div>
        <div>
          {file.percent < 100 && (
            <Progress percent={file.percent} type="circle" size={30} />
          )}
          {file.percent === 100 &&
            currentSession?.userId === user?.user_info.id && (
              <Button
                onClick={() => onRemoveFile(file)}
                type="text"
                danger
                loading={loadingFileUid === file.uid}
              >
                <TrashIcon className="size-5" />
              </Button>
            )}
        </div>
      </div>
    );
  };

  return (
    <div className="max-h-[350px] overflow-y-scroll">
      {currentSession?.userId === user?.user_info.id && (
        <Dragger
          multiple={true}
          fileList={fileList}
          disabled={currentSession?.userId !== user?.user_info.id}
          beforeUpload={handleBeforeUpload}
          customRequest={customRequest}
          onChange={({ fileList: newFileList }) => setFileList(newFileList)}
          itemRender={(_originNode, file, _currFileList) => {
            return FileItem(file);
          }}
        >
          <p className="ant-upload-drag-icon">
            <InboxOutlined />
          </p>
          <p className="ant-upload-text">
            Click or drag files to this area to upload
          </p>
          <p className="ant-upload-hint">
            Support for a multiple file upload. Strictly prohibit from uploading
            company data or other band files
          </p>
        </Dragger>
      )}

      {currentSession?.userId !== user?.user_info.id && (
        <>{fileList.length > 0 && fileList.map((file) => FileItem(file))}</>
      )}
    </div>
  );
};

export default UploadTool;