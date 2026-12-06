<script setup lang="ts">
import { useForm, useField } from 'vee-validate'
import * as yup from 'yup'
import { useAuthStore } from '../stores/auth'
import { useAuthForm } from '../composables/useAuthForm'
import AuthShowcase from '../components/AuthShowcase.vue'
import BaseButton from '../components/BaseButton.vue'
import PasswordRequirements from '../components/PasswordRequirements.vue'

const auth = useAuthStore()
const { serverError, submitting, submitAuthAction } = useAuthForm()

const schema = yup.object({
  email: yup.string().required('Email is required').email('Invalid email format'),
  password: yup.string()
    .required('Password is required')
    .min(8, 'At least 8 characters')
    .matches(/[A-Z]/, 'At least one uppercase letter')
    .matches(/[a-z]/, 'At least one lowercase letter')
    .matches(/\d/, 'At least one digit (0–9)'),
  confirmPassword: yup.string()
    .required('Please confirm your password')
    .oneOf([yup.ref('password')], 'Passwords do not match'),
})

const { handleSubmit, errors: formErrors } = useForm({ validationSchema: schema })

const { value: email, meta: emailMeta } = useField<string>('email', undefined, { validateOnValueUpdate: true })
const { value: password, meta: passwordMeta } = useField<string>('password', undefined, { validateOnValueUpdate: true })
const { value: confirmPassword, meta: confirmPasswordMeta } = useField<string>('confirmPassword', undefined, { validateOnValueUpdate: true })

const submit = handleSubmit((values) =>
  submitAuthAction(() => auth.register(values.email, values.password)),
)

function signInWithGitHub() {
  window.location.href = '/api/auth/github'
}

function signInWithGoogle() {
  window.location.href = '/api/auth/google'
}
</script>

<template>
  <div class="auth-page">
    <div class="auth-shell">
      <AuthShowcase />

      <div class="auth-card">
        <div class="auth-orb" />
        <div class="auth-card-brand">
          <span class="brand-mark auth-brand-mark" aria-hidden="true">W</span>
          <span class="auth-showcase-name">Wallet</span>
        </div>
        <h1 class="auth-title">Create your account</h1>
        <p class="auth-tagline">Set up your first account in under a minute.</p>

        <form novalidate :aria-busy="submitting" @submit.prevent="submit">
          <div class="form-group">
            <label for="register-email">Email</label>
            <input
              id="register-email"
              v-model="email"
              name="email"
              autocomplete="username"
              required
              :aria-invalid="!!formErrors.email"
              :aria-describedby="formErrors.email ? 'register-email-error' : undefined"
              type="email"
              placeholder="you@example.com"
              :class="{
                'input-valid': emailMeta.dirty && emailMeta.valid,
                'input-invalid': emailMeta.dirty && !emailMeta.valid
              }"
            />
            <p v-if="formErrors.email" id="register-email-error" class="field-error">{{ formErrors.email }}</p>
          </div>
          <div class="form-group">
            <label for="register-password">Password</label>
            <input
              id="register-password"
              v-model="password"
              name="password"
              autocomplete="new-password"
              required
              :aria-invalid="!!formErrors.password"
              :aria-describedby="formErrors.password ? 'register-password-error' : undefined"
              type="password"
              placeholder="••••••••"
              :class="{
                'input-valid': passwordMeta.dirty && passwordMeta.valid,
                'input-invalid': passwordMeta.dirty && !passwordMeta.valid
              }"
            />
            <p v-if="formErrors.password" id="register-password-error" class="field-error">{{ formErrors.password }}</p>
            <PasswordRequirements :password="password ?? ''" />
          </div>
          <div class="form-group">
            <label for="register-confirm-password">Confirm Password</label>
            <input
              id="register-confirm-password"
              v-model="confirmPassword"
              name="confirm-password"
              autocomplete="new-password"
              required
              :aria-invalid="!!formErrors.confirmPassword"
              :aria-describedby="formErrors.confirmPassword ? 'register-confirm-password-error' : undefined"
              type="password"
              placeholder="••••••••"
              :class="{
                'input-valid': confirmPasswordMeta.dirty && confirmPasswordMeta.valid,
                'input-invalid': confirmPasswordMeta.dirty && !confirmPasswordMeta.valid
              }"
            />
            <p v-if="formErrors.confirmPassword" id="register-confirm-password-error" class="field-error">{{ formErrors.confirmPassword }}</p>
          </div>
          <p v-if="serverError" class="error-msg" role="alert">{{ serverError }}</p>
          <BaseButton type="submit" variant="primary" :loading="submitting" class="btn-block" style="margin-top: 8px">Create Account</BaseButton>
        </form>

        <div class="auth-divider">or</div>

        <div class="oauth-buttons">
          <button type="button" class="btn-oauth" :disabled="submitting" @click="signInWithGitHub">
            <svg width="20" height="20" viewBox="0 0 98 96" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
              <path fill-rule="evenodd" clip-rule="evenodd" d="M48.854 0C21.839 0 0 22 0 49.217c0 21.756 13.993 40.172 33.405 46.69 2.427.49 3.316-1.059 3.316-2.362 0-1.141-.08-5.052-.08-9.127-13.59 2.934-16.42-5.867-16.42-5.867-2.184-5.704-5.42-7.17-5.42-7.17-4.448-3.015.324-3.015.324-3.015 4.934.326 7.523 5.052 7.523 5.052 4.367 7.496 11.404 5.378 14.235 4.074.404-3.178 1.699-5.378 3.074-6.6-10.839-1.141-22.243-5.378-22.243-24.283 0-5.378 1.94-9.778 5.014-13.2-.485-1.222-2.184-6.275.486-13.038 0 0 4.125-1.304 13.426 5.052a46.97 46.97 0 0 1 12.214-1.63c4.125 0 8.33.571 12.213 1.63 9.302-6.356 13.427-5.052 13.427-5.052 2.67 6.763.97 11.816.485 13.038 3.155 3.422 5.015 7.822 5.015 13.2 0 18.905-11.404 23.06-22.324 24.283 1.78 1.548 3.316 4.481 3.316 9.126 0 6.6-.08 11.897-.08 13.526 0 1.304.89 2.853 3.316 2.364 19.412-6.52 33.405-24.935 33.405-46.691C97.707 22 75.788 0 48.854 0z" fill="currentColor" />
            </svg>
            Continue with GitHub
          </button>
          <button type="button" class="btn-oauth" :disabled="submitting" @click="signInWithGoogle">
            <svg width="20" height="20" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
              <path d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z" fill="#4285F4" />
              <path d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" fill="#34A853" />
              <path d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l3.66-2.84z" fill="#FBBC05" />
              <path d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" fill="#EA4335" />
            </svg>
            Continue with Google
          </button>
        </div>

        <p class="auth-link">
          Already have an account? <RouterLink to="/login">Log In</RouterLink>
        </p>
      </div>
    </div>
  </div>
</template>
