import React, { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { Copy, Check } from 'lucide-react';
import { isSafeExternalUrl } from '../utils/actionExecutor';

const CodeBlock = ({ className, children }) => {
  const [copied, setCopied] = useState(false);
  const content = String(children).replace(/\n$/, '');
  const isInline = !className && !String(children).includes('\n');

  if (isInline) {
    return (
      <code className="px-1.5 py-0.5 rounded bg-slate-200/70 dark:bg-slate-800 text-amber-700 dark:text-amber-300 font-mono text-xs">
        {children}
      </code>
    );
  }

  const handleCopy = () => {
    navigator.clipboard?.writeText(content);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  return (
    <div className="my-2 rounded-xl overflow-hidden border border-slate-300 dark:border-slate-700 bg-slate-900 text-slate-100">
      <div className="flex items-center justify-between px-3 py-1.5 bg-slate-800 text-[10px] font-mono text-slate-400 uppercase">
        <span>{className ? className.replace('language-', '') : 'code'}</span>
        <button
          type="button"
          onClick={handleCopy}
          className="inline-flex items-center gap-1 text-slate-300 hover:text-amber-400 transition-colors"
        >
          {copied ? <Check size={12} /> : <Copy size={12} />}
          <span>{copied ? 'Copied' : 'Copy'}</span>
        </button>
      </div>
      <pre className="p-3 overflow-x-auto text-xs font-mono leading-relaxed">
        <code>{content}</code>
      </pre>
    </div>
  );
};

const MarkdownMessage = ({ content }) => {
  return (
    <div className="prose prose-sm dark:prose-invert max-w-none break-words space-y-2 text-sm leading-relaxed">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          a: ({ href, children }) => {
            if (!isSafeExternalUrl(href)) {
              return <span className="underline text-slate-400">{children}</span>;
            }
            return (
              <a
                href={href}
                target="_blank"
                rel="noopener noreferrer"
                className="text-amber-600 dark:text-amber-400 underline font-semibold hover:text-amber-500"
              >
                {children}
              </a>
            );
          },
          code: CodeBlock,
          table: ({ children }) => (
            <div className="my-2 overflow-x-auto rounded-xl border border-slate-200 dark:border-slate-700">
              <table className="w-full text-xs text-left border-collapse">{children}</table>
            </div>
          ),
          thead: ({ children }) => (
            <thead className="bg-slate-200/70 dark:bg-slate-800 text-slate-700 dark:text-slate-200 font-bold">
              {children}
            </thead>
          ),
          th: ({ children }) => <th className="px-3 py-2 border-b border-slate-300 dark:border-slate-700">{children}</th>,
          td: ({ children }) => <td className="px-3 py-2 border-b border-slate-200 dark:border-slate-800">{children}</td>,
          h3: ({ children }) => <h3 className="text-base font-extrabold text-slate-900 dark:text-white mt-2 mb-1">{children}</h3>,
          ul: ({ children }) => <ul className="list-disc pl-5 space-y-1">{children}</ul>,
          ol: ({ children }) => <ol className="list-decimal pl-5 space-y-1">{children}</ol>,
          blockquote: ({ children }) => (
            <blockquote className="border-l-4 border-amber-500 pl-3 py-1 my-2 bg-amber-500/5 rounded-r-lg text-xs">
              {children}
            </blockquote>
          ),
        }}
      >
        {content || ''}
      </ReactMarkdown>
    </div>
  );
};

export default MarkdownMessage;
