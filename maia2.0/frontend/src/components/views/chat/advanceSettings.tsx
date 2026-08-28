import { useEffect, useState } from "react";
import { InformationCircleIcon } from "@heroicons/react/24/outline";
import {
  Checkbox,
  Flex,
  Radio,
  Select,
  Slider,
  Tooltip,
  Typography,
  Divider
} from "antd";
import {
  useCurrentSettings,
  ScopeType,
} from "../../../hooks/ChatContextProvider";
import { toTitleCase } from "../../utils";
import { useConfirm } from "../../../hooks/ConfirmContext";
import { useApp } from "../../../hooks/provider";
import { v4 as uuidv4 } from "uuid";

const { Title, Text } = Typography;

interface Setting {
  name: string;
  label: string;
  minValue?: number;
  maxValue?: number;
  step?: number;
  defaultValue?: number;
  defaultImgValue?: string;
  info: string;
  currentValue?: number | string;
  dropdownValues?: string[];
  hide: boolean;
}

enum ModelType {
  TEXT = "text",
  IMAGE_GENERATION = "image-generation",
  IMAGE_ANALYSIS = "image-analysis",
}

const AdvanceSettings = () => {
  const { user, chatDepartment } = useApp();
  const [selectedModel, setSelectedModel] = useState<string | undefined>(
    undefined
  );

  const [modelContext, setModelContext] = useState<"presets" | "custom">(
    "presets"
  );

  const [conversationStyle, setConversationStyle] = useState<
    "creative" | "balanced" | "precise"
  >("balanced");

  const [settings, setSettings] = useState<any[]>([]);

  const [modelSettings, setModelSettings] = useState<Setting[]>([]);

  const [normalSelectedModel, setNormalSelectedModel] = useState<
    string | undefined
  >(undefined);
  const [imageSelectedModel, setImageSelectedModel] = useState<
    string | undefined
  >(undefined);

  const [modelDropdownDisabled, setModelDropdownDisabled] =
    useState<boolean>(false);
  const [
    imageGenCustomDimensionsDisabled,
    setimageGenCustomDimensionsDisabled,
  ] = useState<boolean>(true);

  const {
    setCurrentSettingsContext,
    setInteractedWithChat,
    setScoreThreshold,
    scoreThreshold,
    selectedKnowledgeBase,
    currentKnowledgeBase,
    currentScope,
  } = useCurrentSettings();

  const { showConfirm, resetModal, setResetModal, currentInSessionFileType } =
    useConfirm();
  const { modelConfigs } = useApp();

  const getParticularModel = (model: any, modelType: ModelType) => {
    return model.filter((m: any) => m.modelType.includes(modelType.trim()));
  };

  useEffect(() => {
    const completeModelData = getCompleteModelData(modelConfigs);
    setModelSettings(completeModelData);
  }, [modelConfigs]);

  useEffect(() => {
    if (selectedModel) {
      const model = settings.find((m: any) => m.name === selectedModel);
      if (model) {
        let currentModelSettings: Record<string, number | string> = {
          key: model.key,
          model: model.name,
          token_count_display: model.token_count_display,
        };

        if (modelContext === "presets" && currentScope !== ScopeType.ImageGeneration) {
          currentModelSettings = {
            ...currentModelSettings,
            ...model.preset[conversationStyle],
            ...model.settings.reduce((acc: any, setting: any) => {
              if (model.preset_config.includes(setting.name)) {
                acc[setting.name] = setting.defaultValue;
              }
              return acc;
            }, {}),
          };
        } else {
          currentModelSettings = {
            ...currentModelSettings,
            ...model.settings.reduce((acc: any, setting: any) => {
              acc[setting.name] = setting.defaultValue;
              return acc;
            }, {}),
          };
        }

        if (currentScope === ScopeType.ImageGeneration) {
          const { image_size_width, image_size_height, image_size, ...rest } =
            currentModelSettings;
          setCurrentSettingsContext({
            ...rest,
            image_size: imageGenCustomDimensionsDisabled
              ? image_size
              : `${image_size_width}x${image_size_height}`,
          });
        } else {
          setCurrentSettingsContext(currentModelSettings);
        }
      }
    }
  }, [
    imageGenCustomDimensionsDisabled,
    selectedModel,
    settings,
    modelContext,
    conversationStyle,
  ]);

  const getCompleteModelData = (configs: any) => {
    return configs
      .filter((config: any) => {
        const configKey: any = Object.keys(config)[0];
        const modelConfig = config[configKey];
        return modelConfig.used_by && modelConfig.used_by.includes("chat");
      })
      .map((config: any) => {
        const configKey: any = Object.keys(config)[0];
        const modelConfig = config[configKey];
        return {
          name: modelConfig.model_name,
          key: modelConfig.model_id,
          default: modelConfig?.default ?? false,
          nonDefaultArg: modelConfig?.fixed_parameters ?? [],
          modelType: modelConfig?.model_type,
          preset: modelConfig?.preset,
          preset_config: modelConfig?.preset_config,
          token_count_display: modelConfig?.token_count_display || false,
          settings: modelConfig.build_config.map((settingName: string) => {
            const setting = modelConfig[settingName];
            return {
              name: settingName,
              label: setting?.label,
              dropdownValues: setting?.dropdownValues,
              minValue: setting?.min_value,
              maxValue: setting?.max_value,
              step: setting?.step,
              defaultValue: setting?.default,
              info: setting?.info,
              hide: false,
              defaultImgValue: modelConfig?.defaultImgValue,
              showOnPreset: modelConfig?.preset_config?.includes(settingName),
            };
          }),
        };
      });
  };

  const updateSettingsBasedOnScope = (
    modelSettings: any[],
    modelType: ModelType,
    selectedModelState: string | undefined,
    setSelectedModelState: React.Dispatch<
      React.SetStateAction<string | undefined>
    >
  ) => {
    const filteredModels = getParticularModel(modelSettings, modelType);
    const sortedConfigs = filteredModels.sort((a: any, b: any) =>
      a.name.localeCompare(b.name)
    );
    setSettings(sortedConfigs);

    const defaultModel = filteredModels.find((model: any) =>
      selectedModelState ? model.name === selectedModelState : model.default
    );
    if (!defaultModel) {
      setSelectedModel(filteredModels[0]?.name);
      setSelectedModelState(filteredModels[0]?.name);
    } else {
      setSelectedModel(defaultModel.name);
      setSelectedModelState(defaultModel.name);
    }
  };

  useEffect(() => {
    if (currentScope && modelSettings.length > 0) {
      if (currentScope === ScopeType.ImageGeneration) {
        setModelContext("custom");
        setModelDropdownDisabled(false);
        updateSettingsBasedOnScope(
          modelSettings,
          ModelType.IMAGE_GENERATION,
          imageSelectedModel,
          setImageSelectedModel
        );
      } else if (currentScope === ScopeType.InSessionImageChat) {
        setModelDropdownDisabled(false);
        updateSettingsBasedOnScope(
          modelSettings,
          ModelType.IMAGE_ANALYSIS,
          normalSelectedModel,
          setNormalSelectedModel
        );
      } else {
        setModelDropdownDisabled(false);
        updateSettingsBasedOnScope(
          modelSettings,
          ModelType.TEXT,
          normalSelectedModel,
          setNormalSelectedModel
        );
      }
    }
  }, [currentScope, modelSettings]);

  useEffect(() => {
    if (resetModal) {
      resetModalToDefault();
    }
  }, [resetModal]);

  const resetModalToDefault = () => {
    const getNormalModelData = getParticularModel(
      modelSettings,
      ModelType.TEXT
    );
    const sortedConfigs = getNormalModelData.sort((a: any, b: any) =>
      a.name.localeCompare(b.name)
    );

    setSettings(sortedConfigs);

    const defaultModel = getNormalModelData.find((model: any) => model.default);
    if (!defaultModel) {
      setSelectedModel(getNormalModelData[0]?.name);
      setNormalSelectedModel(getNormalModelData[0]?.name);
    } else {
      setSelectedModel(defaultModel.name);
      setNormalSelectedModel(defaultModel.name);
    }
  };

  const handleModelChange = async (value: string) => {
    const model = settings.find((m: any) => m.name === value);
    if (
      Array.isArray(currentKnowledgeBase) &&
      currentKnowledgeBase.length > 0 &&
      selectedKnowledgeBase
    ) {
      const selectedKB = currentKnowledgeBase.find((item: any) => {
        if (item.typ === "Database") {
          return item.index_name === selectedKnowledgeBase;
        } else {
          return item.index === selectedKnowledgeBase;
        }
      });
      if (
        (selectedKB.typ === "Database" &&
          model?.name === "Llama 3 70B Instruct") ||
        (currentInSessionFileType ===
          "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" &&
          model?.name === "Llama 3 70B Instruct")
      ) {
        const userConfirmed = await showConfirm();
        if (userConfirmed) {
          setResetModal(true);
          return;
        }
      }
    }

    setSelectedModel(value);

    currentScope !== ScopeType.ImageGeneration
      ? setNormalSelectedModel(value)
      : setImageSelectedModel(value);
    setInteractedWithChat(true);
  };

  const handleSettingChange = (value: number, index: number) => {
    setSettings((prev: any) => {
      const newSettings = [...prev];
      const model = newSettings.find(
        (model: any) => model.name === selectedModel
      );
      model.settings[index].defaultValue = value;
      const sliderChangeName = model.settings[index].name;
      newSettings.forEach((setting) => {
        if (setting.nonDefaultArg.includes(sliderChangeName)) {
          setting.settings.forEach((setting: any) => {
            if (setting.name === sliderChangeName) {
              setting.defaultValue = value;
            }
          });
        }
      });
      return newSettings;
    });
  };

  const handleImageControls = (settingName: string): boolean => {
    const isCustomDimension =
      settingName === "image_size_height" || settingName === "image_size_width";
    const imageSize = settingName === "image_size";

    if (isCustomDimension && imageGenCustomDimensionsDisabled) return true;
    if (imageSize && !imageGenCustomDimensionsDisabled) return true;
    return false;
  };

  return user?.isAdvancedUser ? (
    <div>
      { !(user?.departments.filter( (item) => item.dpt === chatDepartment)[0]?.isAdmin) && <Divider plain style={{ margin: "10px 0" }}></Divider>}
      <Title level={4}>Advanced Settings</Title>
      <Title level={5}>Model Settings</Title>

      <Flex gap="middle" vertical className="mb-5">
        <Text>
          AI Model{" "}
          <Text type="danger">
            (Switching models will reset the current conversation)
          </Text>
        </Text>

        <Select
          onChange={handleModelChange}
          placeholder="Select a model"
          value={selectedModel}
          disabled={modelDropdownDisabled}
        >
          {settings.map((model: any) => (
            <Select.Option key={uuidv4()} value={model.name}>
              {model.name}
            </Select.Option>
          ))}
        </Select>
      </Flex>

      {currentScope !== ScopeType.ImageGeneration && (
        <Radio.Group
          value={modelContext}
          buttonStyle="solid"
          className="w-full mb-5"
          onChange={(e) => {
            setModelContext(e.target.value);
          }}
        >
          <Radio.Button value="presets" className="w-1/2 text-center">
            Presets
          </Radio.Button>
          <Radio.Button value="custom" className="w-1/2 text-center">
            Custom
          </Radio.Button>
        </Radio.Group>
      )}

      {modelContext === "presets" && currentScope !== ScopeType.ImageGeneration && (
        <div className="mb-5">
          <label className="block text-sm font-medium text-gray-700">
            Choose a conversation style
          </label>
          <Radio.Group
            value={conversationStyle}
            size="large"
            buttonStyle="solid"
            className="w-full"
            onChange={(e) => {
              setConversationStyle(e.target.value);
            }}
          >
            <Radio.Button value="creative" className="w-1/3">
              <div className="flex flex-col text-center">
                <span className="text-xs">More </span>
                <span className="text-sm">Creative</span>
              </div>
            </Radio.Button>
            <Radio.Button value="balanced" className="w-1/3">
              <div className="flex flex-col text-center">
                <span className="text-xs">More</span>
                <span className="text-sm">Balanced</span>
              </div>
            </Radio.Button>
            <Radio.Button value="precise" className="w-1/3">
              <div className="flex flex-col text-center">
                <span className="text-xs">More </span>
                <span className="text-sm">Precise</span>
              </div>
            </Radio.Button>
          </Radio.Group>
        </div>
      )}

      <Flex vertical gap="small">
        {settings.length > 0 &&
          settings
            .find((model: any) => model.name === selectedModel)
            .settings.map((setting: any, index: number) => (
              <div
                key={uuidv4()}
                className={
                  setting.hide ||
                    handleImageControls(setting.name) ||
                    (modelContext === "presets" && !setting.showOnPreset)
                    ? "hidden"
                    : "block"
                }
              >
                <Text className="flex items-center justify-between">
                  <span>{`${setting.label}: ${setting.defaultValue}`} </span>

                  {setting.info && (
                    <Tooltip
                      title={
                        <span style={{ whiteSpace: "pre-line" }}>{setting.info}</span>
                      }
                      className="w-5 h-5 cursor-pointer inline-block opacity-50"
                    >
                      <InformationCircleIcon></InformationCircleIcon>
                    </Tooltip>
                  )}
                </Text>
                {setting.name !== "image_style" &&
                  setting.name !== "image_size" &&
                  setting.name !== "image_quality" && (
                    <Slider
                      key={uuidv4()}
                      min={Number(setting.minValue)}
                      max={Number(setting.maxValue)}
                      step={Number(setting.step)}
                      defaultValue={Number(setting.defaultValue)}
                      onChangeComplete={(value) =>
                        handleSettingChange(value, index)
                      }
                    />
                  )}

                {setting?.dropdownValues && (
                  <Select
                    className="flex items-center justify-between mb-5"
                    defaultValue={setting?.defaultValue}
                    onChange={(value) => handleSettingChange(value, index)}
                  >
                    {setting?.dropdownValues &&
                      setting?.dropdownValues.length > 0 &&
                      setting.dropdownValues?.map((item: any) => (
                        <Select.Option key={uuidv4()} value={item}>
                          {toTitleCase(item)}
                        </Select.Option>
                      ))}
                  </Select>
                )}
              </div>
            ))}
      </Flex>

      {selectedKnowledgeBase && (
        <Flex gap="middle" vertical className="mb-5">
          <Text className="flex items-center justify-between">
            <span>Score Threshold: {scoreThreshold}</span>
            <Tooltip
              title={<span>Limits the documents used as references by their similarity score.<br/><br/>Higher value → Use documents high in similarity.<br/><br/>Lower value → Use documents even if they have low similarity.<br/><br/>Note: Setting this value too high may filter out all document chunks that should be used as a reference!</span>}
              className="w-5 h-5 cursor-pointer inline-block opacity-50"
            >
              <InformationCircleIcon></InformationCircleIcon>
            </Tooltip>
          </Text>
          <Slider
            min={0.0}
            max={1.0}
            step={0.1}
            defaultValue={scoreThreshold}
            onChangeComplete={(value) => setScoreThreshold(value)}
          />
        </Flex>
      )}
    </div>
  ) : null;
};
export default AdvanceSettings;
