
import { renderToStaticMarkup } from "react-dom/server";

export function parseAnswerToHtml(answer: string): any {
    
    if(answer === undefined){
        return ""
    }

    const parts = answer.split(/(\[\[\d+\]\])/g);

    const fragments: string[] = parts.map((part, index) => {
        if (index % 2 === 0) {
            return part;
        } else {
            let match = part.match(/\d+/);
            let value = match ? match[0] : "";
            return renderToStaticMarkup(
                <a className="supContainer">
                    <sup>{value}</sup>
                </a>
            );
        }
    });

    return {
        answerHtml: fragments.join("")
    };
}