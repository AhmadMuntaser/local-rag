import ReactMarkdown from "react-markdown";
import rehypeHighlight from "rehype-highlight";
import remarkGfm from "remark-gfm";
import type { ChatMessage } from "../types";
import CitationsPanel from "./CitationsPanel";

interface Props {
  message: ChatMessage;
  onOpenDoc?: (docId: string) => void;
}

export default function MessageBubble({ message, onOpenDoc }: Props) {
  const isUser = message.role === "user";
  return (
    <div className={`flex ${isUser ? "justify-end" : "justify-start"}`}>
      <div
        className={`max-w-[80%] rounded-lg px-3 py-2 ${
          isUser ? "bg-slate-800 text-white" : "bg-white text-slate-800 shadow-sm"
        }`}
      >
        {isUser ? (
          <p className="whitespace-pre-wrap" style={{ unicodeBidi: "plaintext" }}>
            {message.content}
          </p>
        ) : (
          <div className="markdown-body prose prose-sm max-w-none">
            <ReactMarkdown
              remarkPlugins={[remarkGfm]}
              rehypePlugins={[rehypeHighlight]}
            >
              {message.content || (message.streaming ? "…" : "")}
            </ReactMarkdown>
          </div>
        )}
        {!isUser && message.citations && (
          <CitationsPanel citations={message.citations} onOpenDoc={onOpenDoc} />
        )}
      </div>
    </div>
  );
}
