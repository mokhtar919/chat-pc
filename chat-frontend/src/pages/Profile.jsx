import { useState, useRef, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import {
  ArrowRight,
  Camera,
  User,
  Edit3,
  Shield,
  Bell,
  Eye,
  EyeOff,
  Check,
  X,
  Loader2,
  LogOut,
  Settings,
  Heart,
  MessageCircle,
  Share2
} from 'lucide-react';
import './Profile.css';

const STATUS_OPTIONS = [
  { value: 'online', label: 'متصل', color: '#4ade80' },
  { value: 'away', label: 'بعيد', color: '#fbbf24' },
  { value: 'busy', label: 'مشغول', color: '#f87171' },
  { value: 'offline', label: 'غير متصل', color: '#9ca3af' },
];

export default function Profile() {
  const { user, profile, updateProfile, logout, loadProfile } = useAuth();
  const navigate = useNavigate();
  const fileInputRef = useRef(null);
  
  const [editing, setEditing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState(null);
  
  const [formData, setFormData] = useState({
    name: '',
    bio: '',
    showName: true,
    showAvatar: true,
  });

  useEffect(() => {
    if (profile) {
      setFormData({
        name: profile.name || '',
        bio: profile.bio || '',
        showName: profile.show_name ?? true,
        showAvatar: profile.show_avatar ?? true,
      });
    }
  }, [profile]);

  const handleAvatarClick = () => {
    fileInputRef.current?.click();
  };

  const handleAvatarChange = (e) => {
    const file = e.target.files[0];
    if (file) {
      handleSave({ avatar: file });
    }
  };

  const handleChange = (field, value) => {
    setFormData(prev => ({ ...prev, [field]: value }));
  };

  const handleSave = async (extraData = {}) => {
    setSaving(true);
    setMessage(null);
    
    const data = new FormData();
    if (extraData.avatar) {
      data.append('avatar', extraData.avatar);
    }
    if (formData.name) {
      data.append('name', formData.name);
    }
    if (formData.bio !== undefined) {
      data.append('bio', formData.bio);
    }
    data.append('show_name', formData.showName);
    data.append('show_avatar', formData.showAvatar);
    
    const result = await updateProfile(data);
    
    if (result.success) {
      setMessage({ type: 'success', text: 'تم الحفظ بنجاح' });
      setEditing(false);
      loadProfile();
    } else {
      setMessage({ type: 'error', text: result.message || 'حدث خطأ' });
    }
    
    setSaving(false);
    setTimeout(() => setMessage(null), 3000);
  };

  const handleLogout = () => {
    if (window.confirm('هل تريد تسجيل الخروج؟')) {
      logout();
      navigate('/');
    }
  };

  const handleCancel = () => {
    if (profile) {
      setFormData({
        name: profile.name || '',
        bio: profile.bio || '',
        showName: profile.show_name ?? true,
        showAvatar: profile.show_avatar ?? true,
      });
    }
    setEditing(false);
  };

  return (
    <div className="profile-page">
      <div className="profile-background"></div>
      
      <div className="profile-container">
        <header className="profile-header glass">
          <button className="back-btn" onClick={() => navigate('/chats')}>
            <ArrowRight size={24} />
          </button>
          <h1>الملف الشخصي</h1>
          <button className="settings-btn" onClick={() => navigate('/chats')}>
            <Settings size={24} />
          </button>
        </header>

        {message && (
          <div className={`message-toast ${message.type}`}>
            {message.type === 'success' ? <Check size={18} /> : <X size={18} />}
            {message.text}
          </div>
        )}

        <div className="profile-content">
          <div className="profile-card glass">
            <div className="avatar-section">
              <div className="avatar-wrapper" onClick={handleAvatarClick}>
                {profile?.avatar ? (
                  <img src={profile.avatar} alt="Avatar" className="avatar-image" />
                ) : (
                  <div className="avatar-placeholder">
                    {formData.name?.charAt(0)?.toUpperCase() || '?'}
                  </div>
                )}
                <div className="avatar-overlay">
                  <Camera size={24} />
                </div>
              </div>
              <input
                type="file"
                ref={fileInputRef}
                accept="image/*"
                onChange={handleAvatarChange}
                style={{ display: 'none' }}
              />
              
              <div className="user-status-indicator" style={{ background: '#4ade80' }}></div>
              
              <h2 className="user-name">{profile?.name || user?.name}</h2>
              <span className="user-number">@{profile?.number || user?.number}</span>
              
              {profile?.bio && (
                <p className="user-bio">{profile.bio}</p>
              )}
            </div>

            <div className="profile-stats">
              <div className="stat-item">
                <Heart size={20} className="stat-icon" />
                <span className="stat-value">0</span>
                <span className="stat-label">مفضلات</span>
              </div>
              <div className="stat-item">
                <MessageCircle size={20} className="stat-icon" />
                <span className="stat-value">0</span>
                <span className="stat-label">رسائل</span>
              </div>
              <div className="stat-item">
                <Share2 size={20} className="stat-icon" />
                <span className="stat-value">0</span>
                <span className="stat-label">مشاركات</span>
              </div>
            </div>
          </div>

          <div className="settings-section glass">
            <h3 className="section-title">
              <Edit3 size={20} />
              تعديل الملف الشخصي
            </h3>
            
            <div className="setting-item">
              <label>الاسم</label>
              <div className="input-with-icon">
                <User size={18} />
                <input
                  type="text"
                  value={formData.name}
                  onChange={(e) => handleChange('name', e.target.value)}
                  placeholder="أدخل اسمك"
                  disabled={!editing}
                />
              </div>
            </div>

            <div className="setting-item">
              <label>نبذة عنك</label>
              <div className="input-with-icon">
                <Edit3 size={18} />
                <textarea
                  value={formData.bio}
                  onChange={(e) => handleChange('bio', e.target.value)}
                  placeholder="اكتب نبذة عن نفسك..."
                  disabled={!editing}
                  rows={3}
                />
              </div>
            </div>

            <div className="setting-item toggle-item">
              <div className="toggle-info">
                <Eye size={18} />
                <span>إظهار الاسم</span>
              </div>
              <label className="toggle-switch">
                <input
                  type="checkbox"
                  checked={formData.showName}
                  onChange={(e) => handleChange('showName', e.target.checked)}
                  disabled={!editing}
                />
                <span className="toggle-slider"></span>
              </label>
            </div>

            <div className="setting-item toggle-item">
              <div className="toggle-info">
                <Camera size={18} />
                <span>إظهار الصورة</span>
              </div>
              <label className="toggle-switch">
                <input
                  type="checkbox"
                  checked={formData.showAvatar}
                  onChange={(e) => handleChange('showAvatar', e.target.checked)}
                  disabled={!editing}
                />
                <span className="toggle-slider"></span>
              </label>
            </div>

            <div className="setting-actions">
              {editing ? (
                <>
                  <button
                    className="btn btn-primary"
                    onClick={() => handleSave()}
                    disabled={saving}
                  >
                    {saving ? <Loader2 className="spin" size={18} /> : <Check size={18} />}
                    حفظ
                  </button>
                  <button
                    className="btn btn-secondary"
                    onClick={handleCancel}
                    disabled={saving}
                  >
                    <X size={18} />
                    إلغاء
                  </button>
                </>
              ) : (
                <button
                  className="btn btn-primary"
                  onClick={() => setEditing(true)}
                >
                  <Edit3 size={18} />
                  تعديل
                </button>
              )}
            </div>
          </div>

          <div className="settings-section glass">
            <h3 className="section-title">
              <Shield size={20} />
              الخصوصية
            </h3>
            
            <div className="privacy-options">
              <div className="privacy-item">
                <div className="privacy-info">
                  <h4>من يمكنه رؤيتي</h4>
                  <p>控制谁可以看到您的在线状态</p>
                </div>
                <select className="privacy-select" defaultValue="all">
                  <option value="all">الكل</option>
                  <option value="contacts">المcontacts فقط</option>
                  <option value="none">لا أحد</option>
                </select>
              </div>
              
              <div className="privacy-item">
                <div className="privacy-info">
                  <h4>قراءة الرسائل</h4>
                  <p>إرسال قراءة إيصال</p>
                </div>
                <label className="toggle-switch">
                  <input type="checkbox" defaultChecked />
                  <span className="toggle-slider"></span>
                </label>
              </div>
              
              <div className="privacy-item">
                <div className="privacy-info">
                  <h4>الظهور متصل</h4>
                  <p>إظهار أنك متصل للأخرين</p>
                </div>
                <label className="toggle-switch">
                  <input type="checkbox" defaultChecked />
                  <span className="toggle-slider"></span>
                </label>
              </div>
            </div>
          </div>

          <div className="settings-section glass">
            <h3 className="section-title">
              <Bell size={20} />
              الإشعارات
            </h3>
            
            <div className="privacy-options">
              <div className="privacy-item">
                <div className="privacy-info">
                  <h4>إشعارات الرسائل</h4>
                  <p>تنبيه عند وصول رسالة جديدة</p>
                </div>
                <label className="toggle-switch">
                  <input type="checkbox" defaultChecked />
                  <span className="toggle-slider"></span>
                </label>
              </div>
              
              <div className="privacy-item">
                <div className="privacy-info">
                  <h4>أصوات الإشعارات</h4>
                  <p>تشغيل صوت عند الإشعارات</p>
                </div>
                <label className="toggle-switch">
                  <input type="checkbox" defaultChecked />
                  <span className="toggle-slider"></span>
                </label>
              </div>
              
              <div className="privacy-item">
                <div className="privacy-info">
                  <h4>معاينة الإشعارات</h4>
                  <p>إظهار محتوى الرسالة في الإشعار</p>
                </div>
                <label className="toggle-switch">
                  <input type="checkbox" />
                  <span className="toggle-slider"></span>
                </label>
              </div>
            </div>
          </div>

          <button className="logout-btn glass" onClick={handleLogout}>
            <LogOut size={20} />
            تسجيل الخروج
          </button>
        </div>
      </div>
    </div>
  );
}
