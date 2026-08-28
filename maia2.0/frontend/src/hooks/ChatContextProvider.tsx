import React, { createContext, useState, useContext } from "react";

export enum ScopeType {
  LLMChat = "llm-chat",
  KnowledgeChat = "knowledge-chat",
  InSessionChat = "in-session-chat",
  InSessionImageChat = "in-session-image-chat",
  InternetChat = "internet-chat",
  DatabaseChat = "database-chat",
  ImageGeneration = "image-generation",
  DocumentTranslation = "document-translation",
}

interface CurrentSettingsContextType {
  currentSettingsContext: Record<string, any>;
  setCurrentSettingsContext: React.Dispatch<
    React.SetStateAction<Record<string, any>>
  >;
  hasInteractedWithChat: boolean;
  setInteractedWithChat: React.Dispatch<React.SetStateAction<boolean>>;
  currentKnowledgeBase: Record<string, []>;
  setCurrentKnowledgeBase: React.Dispatch<
    React.SetStateAction<Record<string, []>>
  >;
  setSelectedKnowledgeBase: React.Dispatch<React.SetStateAction<string>>;
  selectedKnowledgeBase: string;
  currentScope: ScopeType;
  setCurrentScope: React.Dispatch<React.SetStateAction<ScopeType>>;
  scoreThreshold: number;
  setScoreThreshold: React.Dispatch<React.SetStateAction<number>>;
  currentInternetSettings: Record<string, any>;
  setCurrentInternetSettings: React.Dispatch<
    React.SetStateAction<Record<string, any>>
  >;
  hrCheckboxValue: boolean;
  setHrCheckboxValue: React.Dispatch<React.SetStateAction<boolean>>;
  hrDefaultKB: Record<string, any> | undefined;
  setHrDefaultKB: React.Dispatch<React.SetStateAction<Record<string, any> | undefined>>;
}

const CurrentSettingsContext = createContext<
  CurrentSettingsContextType | undefined
>(undefined);

export const CurrentSettingsProvider: React.FC<{
  children: React.ReactNode;
}> = ({ children }) => {
  const [currentSettingsContext, setCurrentSettingsContext] = useState<
    Record<string, any>
  >({});
  const [hasInteractedWithChat, setInteractedWithChat] =
    useState<boolean>(false);
  const [currentKnowledgeBase, setCurrentKnowledgeBase] = useState<
    Record<string, any>
  >({});

  const [selectedKnowledgeBase, setSelectedKnowledgeBase] =
    useState<string>("");
  const [currentScope, setCurrentScope] = useState<ScopeType>(
    ScopeType.LLMChat
  );
  const [scoreThreshold, setScoreThreshold] = useState<number>(0.5);
  const [currentInternetSettings, setCurrentInternetSettings] = useState<
    Record<string, any>
  >({});

  const [hrCheckboxValue, setHrCheckboxValue] = useState(false);
  const [hrDefaultKB, setHrDefaultKB] = useState<Record<string, any> | undefined>(undefined);
  
  return (
    <CurrentSettingsContext.Provider
      value={{
        currentSettingsContext,
        setCurrentSettingsContext,
        hasInteractedWithChat,
        setInteractedWithChat,
        currentKnowledgeBase,
        setCurrentKnowledgeBase,
        selectedKnowledgeBase,
        setSelectedKnowledgeBase,
        currentScope,
        setCurrentScope,
        scoreThreshold,
        setScoreThreshold,
        currentInternetSettings,
        setCurrentInternetSettings,
        hrCheckboxValue,
        setHrCheckboxValue,
        hrDefaultKB,
        setHrDefaultKB,
      }}
    >
      {children}
    </CurrentSettingsContext.Provider>
  );
};

export const useCurrentSettings = (): CurrentSettingsContextType => {
  const context = useContext(CurrentSettingsContext);
  if (!context) {
    throw new Error(
      "useCurrentSettings must be used within a CurrentSettingsProvider"
    );
  }
  return context;
};
