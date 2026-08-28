import { ForwardedRef, forwardRef, useImperativeHandle, useState } from "react";
import { message, Select, Tooltip, Typography } from "antd";
import { InformationCircleIcon } from "@heroicons/react/24/outline";
import { useApp } from "../../../hooks/provider";
import {
  convertBase64,
  downloadBase64File,
  fetchJSON,
  getMaiaServerUrl
} from "../../utils";


const DocumentTranslationPanel = forwardRef( (props: any, ref: ForwardedRef<unknown>) => {
  interface TranslationFile {
    file: string;
    name: string;
  }

  const { translationLanguages, user } = useApp();
  const { Title } = Typography;
  const uploadRef = props.uploadRef;
  const handleFileChange: React.ChangeEventHandler<HTMLInputElement> = async (
    event
  ) => {
    if (!event.target.files || event.target.files!.length === 0) {
      return;
    }

    if (!targetLanguage) {
      message.error("The target language field is required.");
      if (uploadRef.current) {
        uploadRef.current.value = "";
      }
      return;
    }

    const files = Array.from(event.target.files!);
    message.info("Translation in progress...");

    for (const file of files) {
      const maxTotalSize = 20 * 1024 * 1024; // 20 MB in bytes

      if (file.size > maxTotalSize) {
        if (uploadRef.current) {
          uploadRef.current.value = "";
        }
        message.error("File size must not exceed 20 MB.");
        return;
      }

      const document: TranslationFile = {
        name: file.name,
        file: await convertBase64(file) as string
      };

      translateDocument(document);
    }
  };

  const languageOptions = translationLanguages.map((language: any) => (
    { value: language.languageCode, label: language.displayName }
  ));

  const [targetLanguage, setTargetLanguage] = useState<string | undefined>(undefined);
  const handleTranslateToChange = async (value: string) => {
    setTargetLanguage(value);
  };

  const serverUrl = getMaiaServerUrl();
  const documentTranslationUrl = `${serverUrl}/translation`;

  const translateDocument = async (document: TranslationFile) => {
    const payload = {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        userId: user?.user_info.id,
        createdBy: user?.user_info.name,
        targetLanguage: targetLanguage,
        document: document?.file
      }),
    };
    const onSuccess = (data: any) => {
      message.success("Translation completed successfully.");
      downloadBase64File(document!.name, data);
    };
    const onError = (error: any) => {
      message.error(error.message);
    };
    fetchJSON(documentTranslationUrl, payload, onSuccess, onError);
    if (uploadRef.current) {
      uploadRef.current.value = "";
    }
  };

  /**
   * Wrapping this component in forwardRef() and using useImperativeHandle() allows the parent component (chatContainer) to call handleFileChange itself.
   * Refer to this youtube video for a helpful explanation:
   *     - https://www.youtube.com/watch?v=Kfr5EAKMIL0
   * 
   * This was added to complete drag-and-drop capability on this component's file <input> element.
   */
  useImperativeHandle(ref, () => {
    return {
      handleFileChange: handleFileChange,
    };
  });

  return (
    <>
      <Title level={5}>Document Translation</Title>
      <Select
        showSearch
        optionFilterProp="label"
        onChange={handleTranslateToChange}
        placeholder="Target Language"
        style={{width: "180px"}}
        options={languageOptions}
      />

      <Tooltip
        title={
          <div>
            To begin the translation process, please select the target language and attach a document by selecting the paperclip icon below.
            <br />
            <br />
            Once the translation is complete, the translated document will be automatically downloaded.
          </div>
        }
        className="w-5 h-5 ml-6 cursor-pointer inline-block opacity-50"
      >
        <InformationCircleIcon></InformationCircleIcon>
      </Tooltip>

      <input
        ref={uploadRef}
        type="file"
        accept=".xls,.xlsx,.pdf,.doc,.docx,.ppt,.pptx"
        multiple
        style={{ display: "none" }}
        onChange={handleFileChange}
      />
    </>
  );
})

export default DocumentTranslationPanel;
