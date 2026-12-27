async function authenticate(event) {
  event.preventDefault()
  const login = event.currentTarget.id === 'login'
  const password = document.querySelector('#password')
  try {
    const response = await fetch(login ? '/admin/login' : '/admin/logout', {
      method: 'POST',
      headers: {'X-OMR': '1', 'Content-Type': 'application/json'},
      body: JSON.stringify(login ? {password: password.value} : {})
    })
    if (!response.ok) {
      const data = await response.json()
      throw new Error(data.error || 'Please try again.')
    }
    location.replace(login ? '/admin' : '/')
  } catch (err) {
    if (login) document.querySelector('#dialog-error').textContent = err.message
    else toast('Could not sign out. Please try again.', true)
  }
}

const loginForm = document.querySelector('#login')
if (loginForm) {
  loginForm.addEventListener('submit', authenticate)
  loginForm.querySelector('button').disabled = false
}
document.querySelector('#logout')?.addEventListener('click', authenticate)
window.addEventListener('pageshow', e => {
  if (e.persisted) location.reload()
})
