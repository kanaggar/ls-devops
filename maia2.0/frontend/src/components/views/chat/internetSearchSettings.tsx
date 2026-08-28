import { useEffect, useState } from "react";
import { InformationCircleIcon } from "@heroicons/react/24/outline";
import { Flex, Radio, Slider, Tooltip, Typography } from "antd";
import { useCurrentSettings } from "../../../hooks/ChatContextProvider";

const { Title, Text } = Typography;

const SEARCH_SCOPE_INFO = "Selected influence search scope, whether basic or advanced";
const TOOL_TIP_INFO = "Influence search scope.\n\nBasic → Scans lesser number of search results to generate the answer, but it will be faster.\n\nAdvanced → Scans higher number of search results to generate the answer, but it will be slower."

interface Setting {
    name: string;
    label: string;
    info: string;
    currentValue?: number;
    defaultValue: number;
    hide: boolean;
}

interface Model {
    name: string;
    default: boolean;
    key: string;
    settings: Setting[];
}

const internetSearchModelData: Model = {
    name: "Internet Search Influence Search Scope",
    key: "internet-search-scope",
    default: true,
    settings: [
        {
            name: "influenceSearchScope",
            label: "Influence Search Scope Choice",
            info: SEARCH_SCOPE_INFO,
            defaultValue: 1,
            hide: false,
        }
    ],
};

const InternetSearchSettings = () => {
    const [settings, setSettings] = useState<Setting[]>([]);
    const [currentSettings, setCurrentSettings] = useState<any>({});
    const { setCurrentInternetSettings } = useCurrentSettings();
    const [selectedValues, setSelectedValues] = useState<number[]>([]);

    const initializeSettings = (modelSettings: any[]) => {
        return modelSettings.map((setting) => ({
            ...setting,
            currentValue: setting.defaultValue,
        }));
    };

    useEffect(() => {
        const initializedSettings = initializeSettings(internetSearchModelData.settings);
        setSettings(initializedSettings);
        setSelectedValues(initializedSettings.map(setting => setting.currentValue || 1));
        setCurrentModelSettings(internetSearchModelData);
    }, []);

    const setCurrentModelSettings = (model: any) => {
        const currentModelSettings = model.settings.reduce(
            (acc: any, setting: any) => {
                acc[setting.name] = setting.defaultValue;
                return acc;
            },
            {}
        );
        currentModelSettings.model = model.name;
        currentModelSettings.key = model.key;
        setCurrentSettings(currentModelSettings);
    };

    useEffect(() => {
        setCurrentInternetSettings(currentSettings);
    }, [currentSettings]);

    const handleChange = (index: number, value: number) => {
        const newSelectedValues = [...selectedValues];
        newSelectedValues[index] = value;
        setSelectedValues(newSelectedValues);

        const newSettings = [...settings];
        newSettings[index].currentValue = value;
        setSettings(newSettings);
        setCurrentSettings((prev: Record<string, any>) => {
            const settingsCopy = { ...prev };
            settingsCopy[newSettings[index].name] = value;
            return settingsCopy;
        });
    };

    return (
        <div className="w-1/2">
            <Title level={5}>Internet Search Settings</Title>
            <Flex vertical gap="small">
                {settings.map((setting, index) => (
                    <div
                        key={setting.name + index}
                        className={setting.hide ? "hidden" : "block"}
                    >
                        <Radio.Group
                            
                            onChange={(e) => handleChange(index, e.target.value)}
                            value={selectedValues[index]}
                        >
                            <Radio value={1}>Basic</Radio>
                            <Radio value={5} className="ml-5">Advanced</Radio>
                        </Radio.Group>
                        <Tooltip
                                title={
                                    <span style={{ whiteSpace: "pre-line" }}>{TOOL_TIP_INFO}</span>
                                }
                                className="w-5 h-5 ml-6 cursor-pointer inline-block opacity-50"
                            >
                                <InformationCircleIcon></InformationCircleIcon>
                            </Tooltip>

                    </div>
                ))}
            </Flex>
        </div>
    );
};

export default InternetSearchSettings;