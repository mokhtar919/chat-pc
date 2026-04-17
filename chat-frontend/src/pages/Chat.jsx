import { useState, useEffect, useRef, useCallback } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { chatService } from '../services/api';
import {
  ArrowRight,
  Send,
  Image,
  Mic,
  Video,
  MoreVertical,
  Loader2,
  Phone,
  X,
  Maximize2,
  Download,
  Play,
  Pause
} from 'lucide-react';
import './Chat.css';

function AudioPlayer({ src, msgId, isPlaying, onPlayPause }) {
  const audioRef = useRef(null);
  const [duration, setDuration] = useState(0);
  const [currentTime, setCurrentTime] = useState(0);
  const [volume, setVolume] = useState(1);
  const [showVolume, setShowVolume] = useState(false);
  const [waveformBars] = useState(() => 
    Array.from({ length: 25 }, () => Math.random() * 0.6 + 0.2)
  );

  useEffect(() => {
    const audio = audioRef.current;
    if (!audio) return;

    const handleLoadedMetadata = () => setDuration(audio.duration);
    const handleTimeUpdate = () => setCurrentTime(audio.currentTime);
    const handleEnded = () => {
      setCurrentTime(0);
      onPlayPause(false);
    };

    audio.addEventListener('loadedmetadata', handleLoadedMetadata);
    audio.addEventListener('timeupdate', handleTimeUpdate);
    audio.addEventListener('ended', handleEnded);

    return () => {
      audio.removeEventListener('loadedmetadata', handleLoadedMetadata);
      audio.removeEventListener('timeupdate', handleTimeUpdate);
      audio.removeEventListener('ended', handleEnded);
    };
  }, [onPlayPause]);

  useEffect(() => {
    if (audioRef.current) {
      audioRef.current.volume = volume;
    }
  }, [volume]);

  useEffect(() => {
    if (audioRef.current) {
      if (isPlaying) {
        audioRef.current.play().catch(() => {});
      } else {
        audioRef.current.pause();
      }
    }
  }, [isPlaying]);

  const togglePlay = () => {
    onPlayPause(!isPlaying);
  };

  const seekBackward = () => {
    if (audioRef.current) {
      audioRef.current.currentTime = Math.max(0, audioRef.current.currentTime - 10);
    }
  };

  const seekForward = () => {
    if (audioRef.current && duration > 0) {
      audioRef.current.currentTime = Math.min(duration, audioRef.current.currentTime + 10);
    }
  };

  const handleVolumeChange = (e) => {
    const newVolume = parseFloat(e.target.value);
    setVolume(newVolume);
  };

  const toggleMute = () => {
    setVolume(prev => prev > 0 ? 0 : 1);
  };

  const formatTime = (seconds) => {
    if (isNaN(seconds)) return '0:00';
    const mins = Math.floor(seconds / 60);
    const secs = Math.floor(seconds % 60);
    return `${mins}:${secs.toString().padStart(2, '0')}`;
  };

  const progress = duration > 0 ? (currentTime / duration) * 100 : 0;

  const handleProgressClick = (e) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const percent = (e.clientX - rect.left) / rect.width;
    if (audioRef.current && duration > 0) {
      audioRef.current.currentTime = percent * duration;
    }
  };

  return (
    <div className="message-media audio">
      <audio ref={audioRef} src={src} preload="metadata" />
      <div className="audio-player-container">
        <button 
          className={`audio-play-btn ${isPlaying ? 'playing' : ''}`}
          onClick={togglePlay}
        >
          {isPlaying ? <Pause size={20} /> : <Play size={20} />}
        </button>
        <div className="audio-info">
          <div className="audio-waveform">
            {waveformBars.map((height, i) => {
              const barProgress = (i / waveformBars.length) * 100;
              const isActive = barProgress < progress;
              return (
                <div 
                  key={i} 
                  className="waveform-bar"
                  style={{ 
                    height: `${height * 100}%`,
                    opacity: isActive ? 1 : 0.4
                  }}
                />
              );
            })}
          </div>
          <div className="audio-time">
            <span>{formatTime(currentTime)}</span>
            <span>{formatTime(duration)}</span>
          </div>
          <div className="audio-progress" onClick={handleProgressClick}>
            <div 
              className="audio-progress-bar" 
              style={{ width: `${progress}%` }}
            />
          </div>
        </div>
        <div className="audio-controls">
          <button className="audio-control-btn" onClick={seekBackward} title="تراجع 10 ثواني">
            <span>-10</span>
          </button>
          <div className="volume-control">
            <button className="audio-control-btn volume-btn" onClick={toggleMute} onMouseEnter={() => setShowVolume(true)} onMouseLeave={() => setShowVolume(false)}>
              {volume === 0 ? '🔇' : volume < 0.5 ? '🔉' : '🔊'}
            </button>
            {showVolume && (
              <div className="volume-slider-container" onMouseEnter={() => setShowVolume(true)} onMouseLeave={() => setShowVolume(false)}>
                <input
                  type="range"
                  min="0"
                  max="1"
                  step="0.1"
                  value={volume}
                  onChange={handleVolumeChange}
                  className="volume-slider"
                />
              </div>
            )}
          </div>
          <button className="audio-control-btn" onClick={seekForward} title="تقدم 10 ثواني">
            <span>+10</span>
          </button>
        </div>
      </div>
    </div>
  );
}

// Global smart cache to persist messages across navigations (WhatsApp-like)
const chatMessagesCache = {};

export default function Chat() {
  const { chatId } = useParams();
  const { user } = useAuth();
  const navigate = useNavigate();
  const messagesEndRef = useRef(null);
  const chatInfoLoaded = useRef(false);
  const pollingRef = useRef(null);
  const wsRef = useRef(null);
  const reconnectTimeoutRef = useRef(null);
  
  // Smart Initialization: If we have cached messages, show them immediately.
  const [messages, setMessages] = useState(() => {
    return chatMessagesCache[chatId] || [];
  });
  const [initialLoading, setInitialLoading] = useState(() => {
    return !chatMessagesCache[chatId] || chatMessagesCache[chatId].length === 0;
  });
  
  const [newMessage, setNewMessage] = useState('');
  const [chatInfo, setChatInfo] = useState(null);
  const [otherUserProfile, setOtherUserProfile] = useState(null);
  const [loading, setLoading] = useState(false);

  // Keep our global cache synced with whatever is displayed
  useEffect(() => {
    if (chatId) {
      chatMessagesCache[chatId] = messages;
    }
  }, [messages, chatId]);
  const [sending, setSending] = useState(false);
  const [showAttach, setShowAttach] = useState(false);
  const [pendingMedia, setPendingMedia] = useState(null);
  const [imageModal, setImageModal] = useState(null);
  const [playingAudio, setPlayingAudio] = useState(null);
  const [audioProgress, setAudioProgress] = useState({});
  
  const imageRef = useRef(null);
  const audioRef = useRef(null);
  const videoRef = useRef(null);

  const loadMessages = useCallback(async () => {
    if (!chatId) return;

    try {
      if (!chatMessagesCache[chatId]) setLoading(true);
      const response = await chatService.getChatMessages(chatId);

      if (response.success) {
        const fetched = response.messages || [];
        setMessages(prev => {
          const tempMsgs = prev.filter(m => m.id && m.id.startsWith('temp_'));
          const stillPending = tempMsgs.filter(t =>
            !fetched.some(fm =>
              fm.content === t.content &&
              String(fm.sender_number) === String(t.sender_number)
            )
          );
          return [...fetched, ...stillPending];
        });
      }
    } catch (error) {
      console.error('Error loading messages:', error);
    } finally {
      setLoading(false);
      setInitialLoading(false);
    }
  }, [chatId]);

  const loadChatInfo = useCallback(async () => {
    if (chatInfoLoaded.current || !user?.token) return;
    
    try {
      const response = await chatService.getChats();
      if (response.success && response.chats) {
        const currentChat = response.chats.find(c => c.id === chatId);
        if (currentChat) {
          chatInfoLoaded.current = true;
          setChatInfo({
            otherUser: currentChat.other_user_number || 'مستخدم',
            otherUserName: currentChat.other_user_name || 'غير معروف'
          });
          
          try {
            const profileRes = await chatService.getUserProfile(currentChat.other_user_number);
            if (profileRes.success) {
              setOtherUserProfile(profileRes.profile);
            }
          } catch (e) {}
        }
      }
    } catch (error) {
      console.error('Error loading chat info:', error);
    }
  }, [chatId, user?.token]);

  useEffect(() => {
    let isUnmounted = false;
    chatInfoLoaded.current = false;
    
    // Only set initial loading if we don't have a cache for this chat
    if (!chatMessagesCache[chatId] || chatMessagesCache[chatId].length === 0) {
      setInitialLoading(true);
      setMessages([]);
    } else {
      setMessages(chatMessagesCache[chatId]);
      setInitialLoading(false); // Instantly loaded from cache!
    }
    
    loadChatInfo();
    // We omit HTTP loadMessages() because we will rely entirely on WS 'history' payload! 
    // This dramatically reduces server load.
    
    const connectWebSocket = () => {
      if (!user?.number || !user?.token) return;
      
      const wsUrl = `ws://localhost:8000/ws/chat/${chatId}/?number=${user.number}&token=${user.token}`;
      wsRef.current = new WebSocket(wsUrl);
      
wsRef.current.onopen = () => {
        console.log('✅ WebSocket connected');
      };
      
      wsRef.current.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          
          if (data.type === 'chat_message' && data.message) {
            const newMsg = data.message;
            
            if (String(newMsg.sender) !== String(user.number) && wsRef.current?.readyState === WebSocket.OPEN) {
              wsRef.current.send(JSON.stringify({ type: 'mark_seen' }));
            }
            
            setMessages(prev => {
              // Check if exact ID already exists (already processed)
              if (prev.some(m => m.id === newMsg.id)) {
                console.log('📨 WS: Message already exists, skipping');
                return prev;
              }
              
              // Replace temp message sent by current user
              const hasTempVersion = prev.some(m =>
                m.id && m.id.startsWith('temp_') &&
                m.content === newMsg.content &&
                String(m.sender_number) === String(newMsg.sender)
              );
              
              if (hasTempVersion) {
                // Swap the temp message with the confirmed real one
                return prev.map(m =>
                  (m.id && m.id.startsWith('temp_') &&
                   m.content === newMsg.content &&
                   String(m.sender_number) === String(newMsg.sender))
                    ? {
                        id: newMsg.id,
                        content: newMsg.content || '',
                        sender_number: newMsg.sender,
                        image: newMsg.image || null,
                        audio: newMsg.audio || null,
                        video: newMsg.video || null,
                        timestamp: newMsg.timestamp,
                        seen: m.seen || false // Preserve WS seen status
                      }
                    : m
                );
              }
              
              // New message from the other user
              return [...prev, {
                id: newMsg.id,
                content: newMsg.content || '',
                sender_number: newMsg.sender,
                image: newMsg.image || null,
                audio: newMsg.audio || null,
                video: newMsg.video || null,
                timestamp: newMsg.timestamp,
                seen: false
              }];
            });
            
            setTimeout(() => {
              messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
            }, 100);
          }
          
          if (data.type === 'messages_seen') {
            const reader = data.reader_number;
            if (String(reader) !== String(user.number)) {
              setMessages(prev => prev.map(m => 
                (String(m.sender_number) === String(user.number) && !m.seen) 
                  ? { ...m, seen: true } 
                  : m
              ));
            }
          }
          
          if (data.type === 'history') {
            const newMessages = data.messages || [];
            setMessages(prev => {
              const tempMsgs = prev.filter(m => m.id && m.id.startsWith('temp_'));
              const stillPendingTemps = tempMsgs.filter(t =>
                !newMessages.some(nm =>
                  nm.content === t.content &&
                  String(nm.sender_number || nm.sender) === String(t.sender_number)
                )
              );
              return [...newMessages, ...stillPendingTemps];
            });
            setInitialLoading(false);
          }
        } catch (e) {
          console.error('Error parsing WebSocket message:', e);
        }
      };
      
      wsRef.current.onerror = (error) => {
        // Prevent noisy unmount logs
        if (wsRef.current?.readyState === WebSocket.OPEN) {
          console.error('❌ WebSocket error:', error);
        }
      };

      wsRef.current.onclose = () => {
        console.log('🔌 WebSocket disconnected');
        if (!isUnmounted) {
          reconnectTimeoutRef.current = setTimeout(connectWebSocket, 3000);
        }
      };
    };

    connectWebSocket();

    return () => {
      isUnmounted = true;
      if (reconnectTimeoutRef.current) {
        clearTimeout(reconnectTimeoutRef.current);
      }
      if (wsRef.current) {
        if (wsRef.current.readyState === WebSocket.OPEN) {
          // Ironclad guarantee: strictly mark as seen right before leaving the chat!
          wsRef.current.send(JSON.stringify({ type: 'mark_seen' }));
        }
        wsRef.current.onclose = null; // prevent reconnect on intentional close
        wsRef.current.close();
      }
    };
  }, [chatId, loadChatInfo, user]);

  useEffect(() => {
    if (messages.length > 0) {
      setTimeout(() => {
        messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
      }, 100);
    }
  }, [messages]);

  const handleSend = async (e) => {
    e.preventDefault();
    if (!newMessage.trim() && !pendingMedia) return;

    const messageText = newMessage.trim();
    const tempId = `temp_${Date.now()}`;
    setNewMessage('');
    setSending(true);

    // Optimistic UI: show message immediately
    const tempMsg = {
      id: tempId,
      content: messageText,
      sender_number: user.number,
      image: pendingMedia?.type === 'image' ? pendingMedia.preview : null,
      audio: pendingMedia?.type === 'audio' ? pendingMedia.preview : null,
      video: pendingMedia?.type === 'video' ? pendingMedia.preview : null,
      timestamp: new Date().toISOString(),
      seen: false
    };
    setMessages(prev => [...prev, tempMsg]);

    // Cleanup UI
    setShowAttach(false);
    const mediaCopy = pendingMedia;
    setPendingMedia(null);
    if (imageRef.current) imageRef.current.value = '';
    if (audioRef.current) audioRef.current.value = '';
    if (videoRef.current) videoRef.current.value = '';

    try {
      // Build form data and actually send to API
      const formData = new FormData();
      if (messageText) formData.append('content', messageText);
      if (mediaCopy?.file) {
        if (mediaCopy.type === 'image') formData.append('image', mediaCopy.file);
        else if (mediaCopy.type === 'audio') formData.append('audio', mediaCopy.file);
        else if (mediaCopy.type === 'video') formData.append('video', mediaCopy.file);
      }

      const response = await chatService.sendMessage(chatId, formData);

      if (response.success && response.message) {
        const realMsg = response.message;
        // Replace temp message with confirmed server message
        setMessages(prev =>
          prev.map(m =>
            m.id === tempId
              ? {
                  id: realMsg.id,
                  content: realMsg.content || '',
                  sender_number: realMsg.sender_number || user.number,
                  image: realMsg.image || null,
                  audio: realMsg.audio || null,
                  video: realMsg.video || null,
                  timestamp: realMsg.timestamp,
                  seen: m.seen || false // Preserve status in case WS already marked it read
                }
              : m
          )
        );
      }
    } catch (error) {
      console.error('❌ Failed to send message:', error);
      // Remove the temp message on failure
      setMessages(prev => prev.filter(m => m.id !== tempId));
    } finally {
      setSending(false);
      if (mediaCopy?.preview) URL.revokeObjectURL(mediaCopy.preview);
    }
  };

  const handleFileSelect = (file, type) => {
    if (!file) return;
    if (pendingMedia?.preview) URL.revokeObjectURL(pendingMedia.preview);
    setPendingMedia({
      file,
      type,
      name: file.name,
      size: file.size,
      preview: URL.createObjectURL(file),
    });
    setShowAttach(false);
  };

  const removePendingMedia = () => {
    if (pendingMedia?.preview) {
      URL.revokeObjectURL(pendingMedia.preview);
    }
    setPendingMedia(null);
  };

  const formatTime = (timestamp) => {
    if (!timestamp) return '';
    const date = new Date(timestamp);
    return date.toLocaleTimeString('ar-EG', { hour: '2-digit', minute: '2-digit' });
  };

  const formatFileSize = (bytes) => {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
  };

  const isMyMessage = (msg) => {
    if (!msg) return false;
    const sender = msg.sender_number || msg.sender;
    return String(sender) === String(user?.number);
  };

  return (
    <div className="chat-page">
      {imageModal && (
        <div className="image-modal" onClick={() => setImageModal(null)}>
          <div className="image-modal-content" onClick={(e) => e.stopPropagation()}>
            <button className="modal-close" onClick={() => setImageModal(null)}>
              <X size={24} />
            </button>
            <img src={imageModal} alt="صورة مكبرة" />
            <div className="modal-actions">
              <a href={imageModal} download className="modal-btn">
                <Download size={20} />
                تحميل
              </a>
            </div>
          </div>
        </div>
      )}

      <header className="chat-header">
        <button className="back-btn" onClick={() => navigate('/chats')}>
          <ArrowRight size={24} />
        </button>
        
        <div className="chat-user-info">
          <div className="chat-avatar" onClick={() => otherUserProfile?.avatar && setImageModal(otherUserProfile.avatar)} style={{ cursor: otherUserProfile?.avatar ? 'pointer' : 'default' }}>
            {otherUserProfile?.avatar ? (
              <img src={otherUserProfile.avatar} alt="Avatar" className="avatar-img" />
            ) : (
              chatInfo?.otherUser?.charAt(0) || chatInfo?.otherUserName?.charAt(0) || '?'
            )}
            {otherUserProfile?.is_online && <div className="online-dot"></div>}
          </div>
          <div className="chat-user-details">
            <h2>{chatInfo?.otherUserName || chatInfo?.otherUser || 'مستخدم'}</h2>
            <span>@{chatInfo?.otherUser || '...'}</span>
          </div>
        </div>

        <button className="action-btn">
          <Phone size={20} />
        </button>
      </header>

      <div className="messages-container">
        {initialLoading ? (
          <div className="loading-messages">
            <Loader2 className="spin" size={40} />
            <p>جاري التحميل...</p>
          </div>
        ) : messages.length === 0 ? (
          <div className="empty-messages">
            <div className="empty-icon">💬</div>
            <h4>لا توجد رسائل</h4>
            <p>ابدأ المحادثة الآن</p>
          </div>
        ) : (
          <div className="messages-list">
            {messages.map((msg, index) => {
              const isMine = isMyMessage(msg);
              
              return (
                <div
                  key={msg.id || `msg-${index}`}
                  className={`message ${isMine ? 'message-sent' : 'message-received'}`}
                >
                  <div className="message-bubble">
                    {msg.content && msg.content.trim() && (
                      <p className="message-text">{msg.content}</p>
                    )}
                    
                    {msg.image && (
                      <div className="message-media" onClick={() => setImageModal(msg.image)}>
                        <img 
                          src={msg.image} 
                          alt="صورة" 
                          className="message-image"
                          loading="lazy"
                          onError={(e) => {
                            e.target.style.display = 'none';
                            e.target.parentElement.innerHTML = '<div class="media-error">فشل تحميل الصورة</div>';
                          }}
                        />
                        <div className="media-overlay">
                          <Maximize2 size={20} />
                        </div>
                      </div>
                    )}
                    
                    {msg.audio && (
                      <AudioPlayer 
                        src={msg.audio} 
                        msgId={msg.id}
                        isPlaying={playingAudio === msg.id}
                        onPlayPause={(playing) => {
                          if (playing) {
                            setPlayingAudio(msg.id);
                          } else {
                            setPlayingAudio(null);
                          }
                        }}
                      />
                    )}
                    
                    {msg.video && (
                      <div className="message-media video">
                        <video controls className="video-player" preload="metadata">
                          <source src={msg.video} type="video/mp4" />
                        </video>
                      </div>
                    )}
                    
                    <div className="message-footer">
                      <span className="message-time">{formatTime(msg.timestamp)}</span>
                      {isMine && (
                        <span className={`message-status ${msg.seen ? 'seen' : ''}`}>
                          {msg.seen ? '✓✓' : '✓'}
                        </span>
                      )}
                    </div>
                  </div>
                </div>
              );
            })}
            <div ref={messagesEndRef} />
          </div>
        )}
        
        {loading && !initialLoading && (
          <div className="loading-indicator">
            <Loader2 className="spin" size={16} />
          </div>
        )}
      </div>

      {pendingMedia && (
        <div className="media-preview-container">
          <div className="media-preview">
            {pendingMedia.type === 'image' && (
              <img src={pendingMedia.preview} alt="Preview" className="preview-thumb" />
            )}
            {pendingMedia.type === 'audio' && (
              <div className="preview-icon audio">
                <Mic size={24} />
              </div>
            )}
            {pendingMedia.type === 'video' && (
              <div className="preview-icon video">
                <Video size={24} />
              </div>
            )}
            <div className="preview-details">
              <span className="preview-type">
                {pendingMedia.type === 'image' && 'صورة'}
                {pendingMedia.type === 'audio' && 'صوت'}
                {pendingMedia.type === 'video' && 'فيديو'}
              </span>
              <span className="preview-name">{pendingMedia.name}</span>
              <span className="preview-size">{formatFileSize(pendingMedia.size)}</span>
            </div>
            <button className="remove-btn" onClick={removePendingMedia}>
              <X size={18} />
            </button>
          </div>
        </div>
      )}

      <form className="message-input-container" onSubmit={handleSend}>
        <button
          type="button"
          className="attach-btn"
          onClick={() => setShowAttach(!showAttach)}
        >
          <MoreVertical size={24} />
        </button>

        {showAttach && (
          <div className="attach-menu">
            <input
              type="file"
              ref={imageRef}
              accept="image/*"
              className="file-input"
              onChange={(e) => handleFileSelect(e.target.files[0], 'image')}
            />
            <button
              type="button"
              className="attach-option"
              onClick={() => imageRef.current?.click()}
            >
              <Image size={20} />
              <span>صورة</span>
            </button>
            
            <input
              type="file"
              ref={audioRef}
              accept="audio/*"
              className="file-input"
              onChange={(e) => handleFileSelect(e.target.files[0], 'audio')}
            />
            <button
              type="button"
              className="attach-option"
              onClick={() => audioRef.current?.click()}
            >
              <Mic size={20} />
              <span>صوت</span>
            </button>
            
            <input
              type="file"
              ref={videoRef}
              accept="video/*"
              className="file-input"
              onChange={(e) => handleFileSelect(e.target.files[0], 'video')}
            />
            <button
              type="button"
              className="attach-option"
              onClick={() => videoRef.current?.click()}
            >
              <Video size={20} />
              <span>فيديو</span>
            </button>
          </div>
        )}

        <div className="input-wrapper">
          <input
            type="text"
            value={newMessage}
            onChange={(e) => setNewMessage(e.target.value)}
            placeholder={pendingMedia ? "أضف رسالة اختيارية..." : "اكتب رسالة..."}
            className="message-input"
          />
        </div>

        <button
          type="submit"
          className="send-btn"
          disabled={!newMessage.trim() && !pendingMedia || sending}
        >
          {sending ? <Loader2 className="spin" size={20} /> : <Send size={20} />}
        </button>
      </form>
    </div>
  );
}
