import { Avatar } from "antd";
import { useApp } from "../../../hooks/provider";

const ChatQuestion = ({ text, imageFile }: any) => {
  const { user } = useApp();

  /* Uncomment this to support first and last name of the user coming from okta
  McGraw Hill uses this pattern */

  // const getAvatarName = () => {
  //   if (user) {
  //     const userName = user.user_info.name.split(".");
  //     return `${userName[0].toUpperCase().charAt(0)}${userName[1]
  //       .toUpperCase()
  //       .charAt(0)}`;
  //   }
  // };

  /* Uncomment this to support first name of the user coming from okta
  Lifescan uses this pattern */
  
  const getAvatarName = () => {
    if (user) {
      const userName = user.user_info.name.split(".");
      return `${userName[0].toUpperCase().charAt(0)}`;
    }
  };

  return (
    <div className="flex text-sm pb-5 md:max-w-3xl lg:max-w-[40rem] xl:max-w-[48rem] mx-auto">
      <div className="flex-shrink-0 py-2">
        <Avatar style={{ backgroundColor: "#edf2f7", color: "#000" }}>
          {getAvatarName()}
        </Avatar>
      </div>

      <div className="w-full py-2 px-3 text-base md:px-4 md:px-5 lg:px-1 xl:px-5">
        <div className="mx-auto flex text-base lg:max-w-[40rem] xl:max-w-[48rem]">
          <div className="flex w-full flex-col">
            <div className="font-semibold select-none text-sm">You</div>
            <div className="text-sm" style={{ whiteSpace: "pre-wrap" }}>{text}</div>
            {imageFile && (
              <img
                src={imageFile}
                alt="uploaded image appears here"
                width={450}
              />
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

export default ChatQuestion;
