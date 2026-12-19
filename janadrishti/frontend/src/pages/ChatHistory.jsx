import React, { useState, useEffect, useContext } from 'react';
import { useNavigate } from 'react-router-dom';
import { ThemeContext } from '../components/themeStore';
import apiClient from '../api/client';
import MarkdownMessage from '../components/MarkdownMessage';
import {
  History, MessageSquare, Plus, Edit3, Trash2, Check, X, ArrowRight
} from 'lucide-react';

const ChatHistory = () => {
  const { ti } = useContext(ThemeContext);
  const navigate = useNavigate();

  const [conversations, setConversations] = useState([]);
  const [selectedDetail, setSelectedDetail] = useState(null);
  const [editingId, setEditingId] = useState(null);
  const [editTitle, setEditTitle] = useState('');
  const [loading, setLoading] = useState(true);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [error, setError] = useState('');

  const loadConversations = async () => {
    setLoading(true);
    try {
      const res = await apiClient.get('/api/assistant/conversations');
      const list = res.data || [];
      setConversations(list);
      if (list.length > 0 && !selectedDetail) {
        previewConversation(list[0].conversation_id);
      }
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to load chat history.');
    } finally {
      setLoading(false);
    }
  };

  const previewConversation = async (convId) => {
    setLoadingDetail(true);
    try {
      const res = await apiClient.get(`/api/assistant/conversations/${convId}`);
      setSelectedDetail(res.data);
    } catch (err) {
      setError(err.response?.data?.detail || 'Unable to load conversation messages.');
    } finally {
      setLoadingDetail(false);
    }
  };

  useEffect(() => {
    loadConversations();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleRename = async (convId) => {
    if (!editTitle.trim()) return;
    try {
      await apiClient.patch(`/api/assistant/conversations/${convId}`, { title: editTitle.trim() });
      setEditingId(null);
      loadConversations();
      if (selectedDetail?.conversation_id === convId) {
        setSelectedDetail({ ...selectedDetail, title: editTitle.trim() });
      }
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to rename conversation.');
    }
  };

  const handleDelete = async (convId) => {
    try {
      await apiClient.delete(`/api/assistant/conversations/${convId}`);
      if (selectedDetail?.conversation_id === convId) {
        setSelectedDetail(null);
      }
      loadConversations();
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to delete conversation.');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <History className="text-blue-600" size={26} />
            <span>{ti('nav.chatHistory')}</span>
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-400 mt-1">
            {ti('citizen.dashboardSubtitle')}
          </p>
        </div>
        <button
          type="button"
          onClick={() => navigate('/citizen/assistant')}
          className="px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-sm font-semibold flex items-center gap-2 self-start"
        >
          <Plus size={16} /> {ti('citizen.newChat')}
        </button>
      </div>

      {error && (
        <div className="rounded-xl bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 p-3 text-sm text-red-700 dark:text-red-300">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Conversation List */}
        <div className="lg:col-span-5 bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 overflow-hidden shadow-sm">
          <div className="p-4 border-b border-slate-200 dark:border-slate-700 font-semibold text-sm text-slate-900 dark:text-white">
            Saved Conversations ({conversations.length})
          </div>
          {loading ? (
            <div className="p-8 text-center text-sm text-slate-500">Loading chat threads...</div>
          ) : conversations.length === 0 ? (
            <div className="p-8 text-center space-y-2">
              <MessageSquare className="mx-auto text-slate-400" size={28} />
              <p className="text-sm text-slate-600 dark:text-slate-400">No conversations yet.</p>
            </div>
          ) : (
            <div className="divide-y divide-slate-100 dark:divide-slate-700 max-h-[600px] overflow-y-auto">
              {conversations.map((conv) => {
                const isSelected = selectedDetail?.conversation_id === conv.conversation_id;
                const isEditing = editingId === conv.conversation_id;
                return (
                  <div
                    key={conv.conversation_id}
                    className={`p-4 cursor-pointer transition-colors ${
                      isSelected ? 'bg-blue-50 dark:bg-blue-900/20' : 'hover:bg-slate-50 dark:hover:bg-slate-700/40'
                    }`}
                    onClick={() => !isEditing && previewConversation(conv.conversation_id)}
                  >
                    {isEditing ? (
                      <div className="flex items-center gap-2" onClick={(e) => e.stopPropagation()}>
                        <input
                          type="text"
                          value={editTitle}
                          onChange={(e) => setEditTitle(e.target.value)}
                          className="flex-1 px-2.5 py-1 rounded border border-blue-400 bg-white dark:bg-slate-900 text-sm"
                        />
                        <button type="button" onClick={() => handleRename(conv.conversation_id)} className="text-emerald-600 p-1">
                          <Check size={16} />
                        </button>
                        <button type="button" onClick={() => setEditingId(null)} className="text-slate-400 p-1">
                          <X size={16} />
                        </button>
                      </div>
                    ) : (
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <h3 className="text-sm font-semibold text-slate-900 dark:text-white truncate">{conv.title}</h3>
                          <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                            {conv.message_count || 0} messages • Updated {new Date(conv.updated_at).toLocaleDateString()}
                          </p>
                        </div>
                        <div className="flex items-center gap-1 shrink-0" onClick={(e) => e.stopPropagation()}>
                          <button
                            type="button"
                            onClick={() => {
                              setEditingId(conv.conversation_id);
                              setEditTitle(conv.title);
                            }}
                            className="p-1.5 rounded text-slate-400 hover:text-blue-600"
                            title="Rename"
                          >
                            <Edit3 size={14} />
                          </button>
                          <button
                            type="button"
                            onClick={() => handleDelete(conv.conversation_id)}
                            className="p-1.5 rounded text-slate-400 hover:text-red-600"
                            title="Delete"
                          >
                            <Trash2 size={14} />
                          </button>
                        </div>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Conversation Preview */}
        <div className="lg:col-span-7 bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 flex flex-col shadow-sm min-h-[420px]">
          {loadingDetail ? (
            <div className="flex-1 flex items-center justify-center text-sm text-slate-500">Loading messages...</div>
          ) : !selectedDetail ? (
            <div className="flex-1 flex items-center justify-center text-sm text-slate-500 p-8 text-center">
              Select a conversation from the left to view its transcript.
            </div>
          ) : (
            <>
              <div className="p-4 border-b border-slate-200 dark:border-slate-700 flex items-center justify-between gap-3">
                <div className="min-w-0">
                  <h2 className="text-base font-bold text-slate-900 dark:text-white truncate">{selectedDetail.title}</h2>
                  <p className="text-xs text-slate-500">Conversation ID: {selectedDetail.conversation_id}</p>
                </div>
                <button
                  type="button"
                  onClick={() => navigate(`/citizen/assistant?conv=${selectedDetail.conversation_id}`)}
                  className="px-3.5 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold flex items-center gap-1.5 shrink-0"
                >
                  Continue in Assistant <ArrowRight size={14} />
                </button>
              </div>
              <div className="p-4 space-y-3 max-h-[540px] overflow-y-auto">
                {(selectedDetail.messages || []).map((m) => (
                  <div
                    key={m.message_id}
                    className={`rounded-xl p-3.5 text-sm ${
                      m.role === 'user'
                        ? 'bg-blue-50 dark:bg-blue-900/20 border border-blue-100 dark:border-blue-800/40 ml-8'
                        : 'bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-700 mr-8'
                    }`}
                  >
                    <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500 mb-1">
                      {m.role === 'user' ? 'You' : 'Janadrishti AI'}
                    </p>
                    <MarkdownMessage content={m.content} />
                  </div>
                ))}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
};

export default ChatHistory;
