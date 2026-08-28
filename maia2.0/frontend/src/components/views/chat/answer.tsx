import { useState, FC, useEffect, useMemo } from "react";
import { Avatar, Button, Collapse, Tooltip } from "antd";
import { CaretRightOutlined, SoundOutlined, PauseCircleOutlined } from "@ant-design/icons";
import ReactMarkdown from "react-markdown";
import rehypeRaw from "rehype-raw";
import remarkGfm from "remark-gfm";
import {
  ArrowPathIcon,
  CheckIcon,
  ChevronLeftIcon,
  ChevronRightIcon,
  DocumentDuplicateIcon,
  SparklesIcon,
  ArrowTopRightOnSquareIcon,
  ArrowDownTrayIcon,
} from "@heroicons/react/24/outline";
import { downloadBase64File, tooltipContent } from "../../utils";
import {
  ScopeType,
  useCurrentSettings,
} from "../../../hooks/ChatContextProvider";
import { useApp } from "../../../hooks/provider";
import { parseAnswerToHtml } from "./answerParser";
import SyntaxHighlighter from "react-syntax-highlighter";
import { atomOneDark } from "react-syntax-highlighter/dist/esm/styles/hljs";

const COPY_SUCCESS_TIMEOUT = 1000;

interface IMessage {
  text: string;
  source_documents: any[];
  image_base64?: string;
}

interface IChatAnswerProps {
  chatId: string;
  chatText: IMessage[];
  isLoading: boolean;
  displayRegenerateButton: boolean;
  handleRegenerate: (id: string, text: string) => void;
  hasError: boolean;
  isStreaming?: boolean;
  errorMsg? :string;
}

const calculateInitialIndex = (chatText: IMessage[]) =>
  chatText.length === 0 ? 0 : chatText.length - 1;

const incrementIndex = (currentIndex: number, length: number): number =>
  (currentIndex + 1) % length;

const decrementIndex = (currentIndex: number, length: number): number =>
  (currentIndex - 1 + length) % length;

const panelStyle: React.CSSProperties = {
  marginBottom: 24,
  background: "#ffffff",
  borderRadius: 10,
  border: "none",
};

const ChatAnswer: FC<IChatAnswerProps> = ({
  chatId,
  chatText,
  isLoading,
  displayRegenerateButton,
  handleRegenerate,
  hasError,
  isStreaming,
  errorMsg
}) => {
  const [isCopied, setIsCopied] = useState<boolean>(false);
  const [isSpeaking, setIsSpeaking] = useState(false)
  const [copiedText, setCopiedText] = useState<string>("");
  const [currentIndex, setCurrentIndex] = useState<number>(
    calculateInitialIndex(chatText)
  );

  const { currentScope } = useCurrentSettings();
  const { speakArray, setSpeakArray } = useApp();
  let speechObject: any;

  const sourceIdPattern = /\[[0123456789abc]{10}\]/g;

  function extractReferenceNumber(item: any) {
    const match = item.page_content.match(/Reference \[(\d+)\]/);
    return match ? parseInt(match[1], 10) : Infinity;
  }
  
  useEffect(() => {
    const f = [{
        id: chatId,
        speakClass: new SpeechSynthesisUtterance(),
        speechSynthesis: window.speechSynthesis,
        isSpeaking: false
    }]

    setSpeakArray([...f, ...speakArray])
  }, [])

  useEffect(() => {
    speechObject = speakArray.find(item => item.id === chatId);
    setIsSpeaking(speechObject?.isSpeaking)
  }, [speakArray, setSpeakArray])

  const parsedAnswer = useMemo(() => {
    if (!isStreaming) {
      if (chatText.length === 0) return;
      if (currentScope == ScopeType.ImageGeneration && chatText.length == 0) {
        return parseAnswerToHtml("");
      }
      if (chatText[currentIndex]?.source_documents?.length > 0) {
        const sortedData = chatText[currentIndex]?.source_documents.sort(
          (a, b) => extractReferenceNumber(a) - extractReferenceNumber(b)
        );
        chatText[currentIndex].source_documents = sortedData;
      }
      return parseAnswerToHtml(chatText[currentIndex]?.text);
    } else {
      return {
        answerHtml: chatText[currentIndex]?.text.replace(sourceIdPattern, ""),
      };
    }
  }, [chatText, currentIndex, isStreaming]);

  useEffect(() => {
    setCurrentIndex(calculateInitialIndex(chatText));
  }, [chatText, copiedText]);

  const handleTextCopy = (text: string) => {
    setCopiedText(text);
    copyChatToClipboard(text.replace(/\[\[\d+\]\]/g, ''));
  };

  const copyChatToClipboard = async (text: string) => {
    try {
      await navigator?.clipboard?.writeText(text);
      setIsCopied(true);
      setTimeout(() => setIsCopied(false), COPY_SUCCESS_TIMEOUT);
    } catch (err) {
      console.error("Failed to copy text: ", err);
    }
  };

  const handleNext = () => {
    setCurrentIndex((prevIndex) => incrementIndex(prevIndex, chatText.length));
  };

  const handlePrevious = () => {
    setCurrentIndex((prevIndex) => decrementIndex(prevIndex, chatText.length));
  };

  const getPanelItems = (source: any) => {
    const items = source.map((item: any, index: number) => {
      return {
        key: index.toString(),
        label:
          item.metadata.source === undefined ? (
            <span>
              Citation <span className="spanIndex">{index + 1}</span>
            </span>
          ) : (
            <span>
              <span className="spanIndex">{index + 1}</span>
              {item.metadata.source}
            </span>
          ),
        children: (
          <p style={{ whiteSpace: "pre-line" }}>{item.page_content.slice(15)}</p>
        ),
        style: panelStyle,
      };
    });

    return items;
  };

  const handleSpeak = (text: string) => {
    const getSpeech = speakArray.find(item => item.id === chatId);
    const index = speakArray.findIndex((item) => item.id === chatId);

    const setVoice = () => {
      if(getSpeech){
        const voices = speechSynthesis.getVoices();
        const selectedVoice = voices.find(voice => voice.name === "Aaron") || null;
        if (selectedVoice) {
          getSpeech.speakClass.voice = selectedVoice;
        }
        getSpeech.speakClass.onend = () => {
          getSpeech.isSpeaking = false
          setIsSpeaking(getSpeech.isSpeaking)
        };
          
        getSpeech.speakClass.text = text;
        getSpeech.speechSynthesis.cancel()
        getSpeech.speechSynthesis.speak(getSpeech.speakClass);
        getSpeech.isSpeaking = true
        setIsSpeaking(getSpeech.isSpeaking)
        setSpeakArray((prevArray) => {
          const newArray = [...prevArray];
          newArray[index] = { ...newArray[index], speakClass: getSpeech.speakClass, isSpeaking: getSpeech.isSpeaking, };
          return newArray;
        });
        setSpeakArray((prevArray) =>
          prevArray.map((item) =>
            item.id === chatId ? { ...item, isSpeaking: true } : { ...item, isSpeaking: false }
          )
        );
      }
    }

    if (speechSynthesis.getVoices().length === 0) {
      speechSynthesis.addEventListener('voiceschanged', setVoice);
    } else {
      setVoice();
    }
  };

  const handleStopSpeak = () => {
    speechSynthesis.cancel();
    const getSpeech = speakArray.find(item => item.id === chatId);
    const index = speakArray.findIndex((item) => item.id === chatId);
    if (getSpeech){
      getSpeech.isSpeaking = false
      setIsSpeaking(getSpeech.isSpeaking)
      setSpeakArray((prevArray) => {
        const newArray = [...prevArray];
        newArray[index] = { ...newArray[index], isSpeaking: getSpeech.isSpeaking, };
        return newArray;
      });
    }
};

  return (
    <div className="flex text-sm pb-5 md:max-w-3xl lg:max-w-[40rem] xl:max-w-[48rem] mx-auto">
      <div className="flex-shrink-0 py-2">
        <Avatar
          style={{ backgroundColor: "#1a77e2", color: "#fff" }}
          icon={<SparklesIcon className="w-5 h-5" />}
        ></Avatar>
      </div>
      <div className="py-2 px-3 text-base md:px-4 md:px-5 lg:px-1 xl:px-5">
        <div
          className="mx-auto flex text-base lg:max-w-[40rem] xl:max-w-[48rem] py-5 px-3"
          style={{ backgroundColor: "#edf2f7", borderRadius: "10px" }}
        >
          <div className="flex w-full flex-col">
            <div className="font-semibold select-none text-sm">MAIA</div>

            {!isLoading && !hasError ? (
              <>
                <ReactMarkdown
                  remarkPlugins={[remarkGfm]}
                  rehypePlugins={[rehypeRaw]}
                  className="text-sm revert-all"
                  children={parsedAnswer?.answerHtml || ""}
                  components={{
                    code(props) {
                      const { children, className, node, ...rest } = props;
                      const match = /language-(\w+)/.exec(className || "");
                      return match ? (
                        <>
                          <div className="card bg-slate-500 flex  p-2 text-white">
                            {<div className="grow">{match[1]}</div>}
                            {isCopied &&
                            (node?.children[0] as HTMLInputElement).value ===
                              copiedText ? (
                              <Tooltip title={tooltipContent.copied} placement="bottom">
                                <button>
                                  <CheckIcon className="w-4 h-4" />
                                </button>
                              </Tooltip>
                            ) : (
                              <Tooltip title={tooltipContent.copy} placement="bottom">
                                <button
                                  onClick={() => {
                                    handleTextCopy(
                                      (node?.children[0] as HTMLInputElement)
                                        .value
                                    );
                                  }}
                                >
                                  <DocumentDuplicateIcon className="w-4 h-4" />
                                </button>
                              </Tooltip>
                            )}
                          </div>

                          <SyntaxHighlighter
                            PreTag="div"
                            children={String(children).replace(/\n$/, "")}
                            style={atomOneDark}
                            language={match[1]}
                          />
                        </>
                      ) : (
                        <code {...rest} className={className}>
                          {children}
                        </code>
                      );
                    },
                  }}
                />

                {
                  /* Display image if image_base64 is present in the chat response*/
                  chatText &&
                  chatText[0] &&
                  chatText[0]["image_base64"] &&
                  chatText[0]["image_base64"].length > 0 ? (
                    <div className="relative cursor-pointer group mt-2">
                      <button
                        type="button"
                        onClick={() =>
                          downloadBase64File(
                            "image.png",
                            chatText[currentIndex].image_base64
                          )
                        }
                        className="absolute right-0 m-2 bg-white rounded w-8 h-8 flex items-center justify-center opacity-0 group-hover:opacity-100 pointer-events-none group-hover:pointer-events-auto transition-opacity duration-300 shadow"
                      >
                        <ArrowDownTrayIcon className="size-5"></ArrowDownTrayIcon>
                      </button>
                      <img
                        className="image"
                        alt="Generated Image"
                        src={chatText[currentIndex].image_base64}
                        width={450}
                      ></img>
                    </div>
                  ) : (
                    <></>
                  )
                }
                {/* 
                {!isStreaming &&
                  chatText[currentIndex] &&
                  (chatText[currentIndex].text = chatText[
                    currentIndex
                  ].text.replace(sourceIdPattern, (match) =>
                    replaceHandler(
                      match,
                      chatText[currentIndex].source_documents
                    )
                  ))} */}

                {!isStreaming && (
                  <>
                    {chatText[currentIndex]?.source_documents &&
                      chatText[currentIndex]?.source_documents.length > 0 && (
                        <div className="py-4">
                          <div className="font-medium text-sm select-none">
                            {" "}
                            Citations:
                          </div>
                          {currentScope === ScopeType.InternetChat ? (
                            <>
                              {Array.from(
                                new Set(
                                  chatText[currentIndex].source_documents.map(
                                    (item) => item.metadata.source
                                  )
                                )
                              ).map((source, index) => (
                                <div className="my-3">
                                  {/* <sup className="supContainer">
                                    {index + 1}
                                  </sup> */}
                                  <a
                                    href={source}
                                    target="_blank"
                                    key={source}
                                    className="text-sm flex items-baseline hover:underline  decoration-[#1a77e2] break-words"
                                  >
                                    <ArrowTopRightOnSquareIcon className="w-3 h-3 mr-1 text-[#1a77e2] " />
                                    <span className="flex-1 flex items-baseline">
                                      {" "}
                                      <span className="spanIndex">
                                        {index + 1}
                                      </span>{" "}
                                      {source}{" "}
                                    </span>
                                  </a>
                                </div>
                              ))}
                            </>
                          ) : (
                            <Collapse
                              bordered={false}
                              expandIcon={({ isActive }) => (
                                <CaretRightOutlined
                                  rotate={isActive ? 90 : 0}
                                />
                              )}
                              style={{
                                background: "transparent",
                                marginTop: "10px",
                                fontSize: 14,
                              }}
                              items={getPanelItems(
                                chatText[currentIndex]?.source_documents
                              )}
                            />
                          )}
                        </div>
                      )}

                    <div className="mt-2 flex gap-3">
                      {chatText.length > 1 && (
                        <div className="flex">
                          <button
                            onClick={handlePrevious}
                            disabled={currentIndex === 0}
                            className={currentIndex === 0 ? "opacity-50" : ""}
                          >
                            <ChevronLeftIcon className="w-4 h-4" />
                          </button>
                          <span className="text-sm">
                            {currentIndex + 1} / {chatText.length}
                          </span>
                          <button
                            onClick={handleNext}
                            disabled={currentIndex === chatText.length - 1}
                            className={
                              currentIndex === chatText.length - 1
                                ? "opacity-50"
                                : ""
                            }
                          >
                            <ChevronRightIcon className="w-4 h-4" />
                          </button>
                        </div>
                      )}

                      { !isSpeaking?(
                        currentScope !== ScopeType.ImageGeneration && (
                        <Tooltip title={tooltipContent.readAloud} placement="bottom">
                        <button
                            onClick={() =>
                            handleSpeak(
                              chatText[currentIndex].text
                            )
                            }
                        >
                            <SoundOutlined className="w-4 h-4" />
                        </button>
                      </Tooltip>
                        ) 
                      ) : ( 
                        currentScope !== ScopeType.ImageGeneration && (
                        <Tooltip title={tooltipContent.stop} placement="bottom">
                        <button
                            onClick={() =>
                            handleStopSpeak()
                            }
                        >
                            <PauseCircleOutlined className="w-4 h-4" />
                        </button>
                      </Tooltip>
                        )
                      ) 
                    }

                      {isCopied && currentScope !== ScopeType.ImageGeneration &&
                      chatText[currentIndex].text === copiedText ? (
                        <Tooltip title={tooltipContent.copied} placement="bottom">
                          <button>
                            <CheckIcon className="w-4 h-4" />
                          </button>
                        </Tooltip>
                      ) : (
                        currentScope !== ScopeType.ImageGeneration && (
                        <Tooltip title={tooltipContent.copy} placement="bottom">
                          <button
                            onClick={() => {
                              handleTextCopy(chatText[currentIndex].text);
                            }}
                          >
                            <DocumentDuplicateIcon className="w-4 h-4" />
                          </button>
                        </Tooltip>
                      )
                      )}

                      {displayRegenerateButton && (
                        <Tooltip title={tooltipContent.regenerate} placement="bottom">
                          <button
                            onClick={() =>
                              handleRegenerate(
                                chatId,
                                chatText[currentIndex].text
                              )
                            }
                          >
                            <ArrowPathIcon className="w-4 h-4" />
                          </button>
                        </Tooltip>
                      )}
                    </div>
                  </>
                )}
              </>
            ) : (
              <>
                {!hasError ? (
                  <div className="dot-flashing"></div>
                ) : (
                  <div className="mt-5">
                    <p>An error was encountered. Please try again or reach out to support for assistance.</p>

                    <div className="mb-4 mt-4">
                      <Collapse
                        bordered={false}
                        size="small"
                        items={[{ key: '1', label: 'Show more', children: <p>{errorMsg}</p> }]}
                      />
                    </div>

                    <Button
                      danger
                      onClick={() =>
                        handleRegenerate(
                          chatId,
                          chatText.length > 0 ? chatText[currentIndex].text : ""
                        )
                      }
                    >
                      Retry
                    </Button>
                  </div>
                )}
              </>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

export default ChatAnswer;