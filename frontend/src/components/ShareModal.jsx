import React, { useState, useEffect } from 'react'
import { X, Share2, Users, Check } from 'lucide-react'
import axios from '../api/axios'
import toast from 'react-hot-toast'

const ShareModal = ({ isOpen, onClose, document }) => {
  const [users, setUsers] = useState([])
  const [selectedUsers, setSelectedUsers] = useState([])
  const [sharedWith, setSharedWith] = useState([])
  const [loading, setLoading] = useState(true)
  const [sharing, setSharing] = useState(false)

  useEffect(() => {
    if (isOpen && document) {
      fetchUsers()
      fetchSharedWith()
    }
  }, [isOpen, document])

  const fetchUsers = async () => {
    try {
      const response = await axios.get('/api/knowledge/users')
      setUsers(response.data)
    } catch (error) {
      console.error('Error fetching users:', error)
      toast.error('Failed to load users')
    } finally {
      setLoading(false)
    }
  }

  const fetchSharedWith = async () => {
    if (!document) return
    try {
      const response = await axios.get(`/api/knowledge/documents/${document.id}/shares`)
      setSharedWith(response.data.map(share => share.shared_with_user_id))
    } catch (error) {
      console.error('Error fetching shares:', error)
    }
  }

  const handleToggleUser = (userId) => {
    setSelectedUsers(prev =>
      prev.includes(userId)
        ? prev.filter(id => id !== userId)
        : [...prev, userId]
    )
  }

  const handleShare = async () => {
    if (selectedUsers.length === 0) {
      toast.error('Please select at least one user')
      return
    }

    setSharing(true)
    try {
      await axios.post(`/api/knowledge/documents/${document.id}/share`, {
        user_ids: selectedUsers
      })
      toast.success(`Document shared with ${selectedUsers.length} user(s)`)
      fetchSharedWith()
      setSelectedUsers([])
    } catch (error) {
      console.error('Error sharing document:', error)
      toast.error('Failed to share document')
    } finally {
      setSharing(false)
    }
  }

  const handleUnshare = async (userId) => {
    try {
      await axios.delete(`/api/knowledge/documents/${document.id}/share/${userId}`)
      toast.success('Document unshared successfully')
      fetchSharedWith()
    } catch (error) {
      console.error('Error unsharing document:', error)
      toast.error('Failed to unshare document')
    }
  }

  if (!isOpen) return null

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
      <div className="bg-white rounded-lg shadow-xl max-w-2xl w-full mx-4 max-h-[80vh] flex flex-col">
        {/* Header */}
        <div className="flex items-center justify-between p-6 border-b">
          <div className="flex items-center">
            <Share2 className="h-5 w-5 text-primary-600 mr-2" />
            <h2 className="text-lg font-semibold text-gray-900">
              Share Document
            </h2>
          </div>
          <button
            onClick={onClose}
            className="text-gray-400 hover:text-gray-600 transition-colors"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Document Info */}
        {document && (
          <div className="px-6 py-4 bg-gray-50 border-b">
            <p className="text-sm text-gray-600">Document:</p>
            <p className="font-medium text-gray-900">{document.title}</p>
          </div>
        )}

        {/* Content */}
        <div className="flex-1 overflow-y-auto p-6">
          {/* Currently Shared With */}
          {sharedWith.length > 0 && (
            <div className="mb-6">
              <h3 className="text-sm font-medium text-gray-900 mb-3 flex items-center">
                <Users className="h-4 w-4 mr-2" />
                Currently Shared With
              </h3>
              <div className="space-y-2">
                {users
                  .filter(user => sharedWith.includes(user.id))
                  .map(user => (
                    <div
                      key={user.id}
                      className="flex items-center justify-between p-3 bg-green-50 border border-green-200 rounded-lg"
                    >
                      <div className="flex items-center">
                        <div className="h-8 w-8 rounded-full bg-green-100 flex items-center justify-center mr-3">
                          <span className="text-sm font-medium text-green-700">
                            {user.name.charAt(0).toUpperCase()}
                          </span>
                        </div>
                        <div>
                          <p className="text-sm font-medium text-gray-900">{user.name}</p>
                          <p className="text-xs text-gray-500">{user.email}</p>
                        </div>
                      </div>
                      <button
                        onClick={() => handleUnshare(user.id)}
                        className="px-3 py-1 text-xs font-medium text-red-600 hover:text-red-800 hover:bg-red-100 rounded transition-colors"
                      >
                        Remove
                      </button>
                    </div>
                  ))}
              </div>
            </div>
          )}

          {/* Share with new users */}
          <div>
            <h3 className="text-sm font-medium text-gray-900 mb-3">
              Share with Users
            </h3>
            {loading ? (
              <div className="text-center py-8">
                <div className="animate-spin h-8 w-8 border-4 border-primary-600 border-t-transparent rounded-full mx-auto"></div>
                <p className="text-sm text-gray-500 mt-2">Loading users...</p>
              </div>
            ) : users.length === 0 ? (
              <p className="text-sm text-gray-500 text-center py-8">
                No other users available
              </p>
            ) : (
              <div className="space-y-2 max-h-64 overflow-y-auto">
                {users
                  .filter(user => !sharedWith.includes(user.id))
                  .map(user => (
                    <label
                      key={user.id}
                      className={`flex items-center p-3 border rounded-lg cursor-pointer transition-colors ${
                        selectedUsers.includes(user.id)
                          ? 'border-primary-500 bg-primary-50'
                          : 'border-gray-200 hover:bg-gray-50'
                      }`}
                    >
                      <input
                        type="checkbox"
                        checked={selectedUsers.includes(user.id)}
                        onChange={() => handleToggleUser(user.id)}
                        className="h-4 w-4 text-primary-600 focus:ring-primary-500 rounded"
                      />
                      <div className="ml-3 flex items-center flex-1">
                        <div className="h-8 w-8 rounded-full bg-gray-100 flex items-center justify-center mr-3">
                          <span className="text-sm font-medium text-gray-700">
                            {user.name.charAt(0).toUpperCase()}
                          </span>
                        </div>
                        <div className="flex-1">
                          <p className="text-sm font-medium text-gray-900">{user.name}</p>
                          <p className="text-xs text-gray-500">{user.email}</p>
                          {user.department && (
                            <p className="text-xs text-gray-400">{user.department}</p>
                          )}
                        </div>
                        {selectedUsers.includes(user.id) && (
                          <Check className="h-5 w-5 text-primary-600" />
                        )}
                      </div>
                    </label>
                  ))}
              </div>
            )}
          </div>
        </div>

        {/* Footer */}
        <div className="flex items-center justify-between p-6 border-t bg-gray-50">
          <p className="text-sm text-gray-500">
            {selectedUsers.length} user(s) selected
          </p>
          <div className="flex space-x-3">
            <button
              onClick={onClose}
              className="px-4 py-2 text-sm font-medium text-gray-700 hover:text-gray-900 transition-colors"
            >
              Cancel
            </button>
            <button
              onClick={handleShare}
              disabled={selectedUsers.length === 0 || sharing}
              className={`px-4 py-2 text-sm font-medium text-white rounded-lg transition-colors ${
                selectedUsers.length === 0 || sharing
                  ? 'bg-gray-400 cursor-not-allowed'
                  : 'bg-primary-600 hover:bg-primary-700'
              }`}
            >
              {sharing ? 'Sharing...' : 'Share Document'}
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}

export default ShareModal
