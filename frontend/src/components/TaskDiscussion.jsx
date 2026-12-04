import { useEffect, useRef, useState } from "react";
import { MessageCircle, Reply, Send } from "lucide-react";
import { apiRequest } from "../api";
import { useAuth } from "../context/AuthContext";

export default function TaskDiscussion({ taskId, taskTitle }) {
  const { token } = useAuth();
  const [comments, setComments] = useState([]);
  const [body, setBody] = useState("");
  const [replyTo, setReplyTo] = useState(null);
  const [activeThreadId, setActiveThreadId] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const composeRef = useRef(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setComments([]);
    setActiveThreadId(null);
    setReplyTo(null);
    setBody("");
    setError("");
    apiRequest(`/api/tasks/${taskId}/comments`, { token })
      .then((response) => {
        if (active) setComments(response.items);
      })
      .catch((requestError) => {
        if (active) setError(requestError.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => { active = false; };
  }, [taskId, token]);

  useEffect(() => {
    if (activeThreadId !== null) composeRef.current?.focus();
  }, [activeThreadId]);

  const openConversation = (comment) => {
    setActiveThreadId(comment.id);
    setReplyTo(comment);
    setBody("");
  };

  const closeConversation = () => {
    setActiveThreadId(null);
    setReplyTo(null);
    setBody("");
  };

  const submitComment = async (event) => {
    event.preventDefault();
    const trimmed = body.trim();
    if (!trimmed) return;
    setSaving(true);
    setError("");
    try {
      const created = await apiRequest(`/api/tasks/${taskId}/comments`, {
        method: "POST",
        token,
        body: {
          body: trimmed,
          parent_comment_id: replyTo?.id || null,
        },
      });
      setComments((current) => [...current, created]);
      setBody("");
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setSaving(false);
    }
  };

  const topLevelComments = comments.filter((comment) => !comment.parent_comment_id);
  const activeThread = topLevelComments.find((comment) => comment.id === activeThreadId);
  const activeReplies = activeThread
    ? comments.filter((comment) => comment.parent_comment_id === activeThread.id)
    : [];

  return (
    <section className="task-discussion" aria-label={`Discussion for ${taskTitle}`}>
      <div className="task-discussion-heading">
        <div><h3><MessageCircle size={17} />Questions & updates</h3><p>Ask a question or share progress with the task team.</p></div>
        <span>{comments.length}</span>
      </div>
      {error && <p className="form-error" role="alert">{error}</p>}
      {loading ? (
        <div className="discussion-empty" role="status">Loading discussion…</div>
      ) : activeThread ? (
        <section className="discussion-conversation" aria-label="Message conversation">
          <button type="button" className="discussion-back" onClick={closeConversation}>Back to updates</button>
          <CommentCard comment={activeThread} />
          {activeReplies.map((reply) => <CommentCard comment={reply} key={reply.id} isReply />)}
        </section>
      ) : topLevelComments.length ? (
        <div className="discussion-thread-list">
          {topLevelComments.map((comment) => (
            <article className="discussion-thread" key={comment.id}>
              <MessagePreview
                comment={comment}
                replyCount={comments.filter((reply) => reply.parent_comment_id === comment.id).length}
                onOpen={() => openConversation(comment)}
                onReply={() => openConversation(comment)}
              />
            </article>
          ))}
        </div>
      ) : (
        <div className="discussion-empty">No questions yet. Start the conversation.</div>
      )}
      <form className="discussion-compose" onSubmit={submitComment}>
        {replyTo && !activeThread && (
          <div className="discussion-replying">
            Replying to {replyTo.author_name || "Former member"}
            <button type="button" onClick={() => setReplyTo(null)}>Cancel</button>
          </div>
        )}
        <textarea
          ref={composeRef}
          value={body}
          onChange={(event) => setBody(event.target.value)}
          maxLength={5000}
          rows={3}
          placeholder={replyTo ? "Write a reply…" : "Ask a question or add an update…"}
          aria-label={replyTo ? "Write a reply" : "Write a question or update"}
        />
        <div className="discussion-compose-footer">
          <small>{body.length}/5000</small>
          <button type="submit" className="button button-primary button-small" disabled={saving || !body.trim()}>
            <Send size={14} />{saving ? "Sending…" : replyTo ? "Reply" : "Send"}
          </button>
        </div>
      </form>
    </section>
  );
}

function MessagePreview({ comment, replyCount, onOpen, onReply }) {
  const author = comment.author_name || "Former member";
  return (
    <div className="discussion-message-preview-row">
      <button type="button" className="discussion-message-preview" aria-label={`Open conversation with ${author}`} onClick={onOpen}>
        <span className="discussion-comment-meta">
          <strong>{author}</strong>
          <time dateTime={comment.created_at}>{new Date(comment.created_at).toLocaleString()}</time>
        </span>
        <span className="discussion-message-preview-body">{comment.body}</span>
        <small>{replyCount ? `${replyCount} ${replyCount === 1 ? "reply" : "replies"}` : "Open conversation"}</small>
      </button>
      <button type="button" className="discussion-reply-button" aria-label={`Reply to ${author}`} onClick={onReply}>
        <Reply size={13} />Reply
      </button>
    </div>
  );
}

function CommentCard({ comment, isReply = false }) {
  return (
    <div className={`discussion-comment ${isReply ? "discussion-comment-reply" : ""}`}>
      <div className="discussion-comment-meta">
        <strong>{comment.author_name || "Former member"}</strong>
        <time dateTime={comment.created_at}>{new Date(comment.created_at).toLocaleString()}</time>
      </div>
      <p>{comment.body}</p>
    </div>
  );
}
