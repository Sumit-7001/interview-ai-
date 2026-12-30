import { useState } from 'react';
import AccountForm, { Field } from '../components/AccountForm';
import GoogleSignInButton from '../components/GoogleSignInButton';
import { useAuth } from '../context/AuthContext';
import { useAlert } from '../context/AlertContext';

const RegisterPage = () => {
  const [firstName, setFirstName] = useState('');
  const [lastName, setLastName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [formError, setFormError] = useState('');
  const { register, googleLogin } = useAuth();
  const { toast } = useAlert();

  const handleGoogleCredential = async (credential) => {
    setFormError('');
    setIsSubmitting(true);
    try {
      await googleLogin(credential);
      toast.success('Signed in with Google! Welcome to InterviewAI.', 'Account Ready');
    } catch (err) {
      const msg = err.message || 'Google sign-in failed. Please try again.';
      setFormError(msg);
      toast.error(msg, 'Google Sign-In Failed');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setFormError('');

    // Basic Validations
    if (password !== confirmPassword) {
      setFormError('Passwords do not match.');
      toast.warning('Passwords do not match.', 'Validation Error');
      return;
    }

    if (password.length < 6) {
      setFormError('Password must be at least 6 characters long.');
      toast.warning('Password must be at least 6 characters long.', 'Weak Password');
      return;
    }

    setIsSubmitting(true);
    try {
      await register(firstName, lastName, email, password);
      toast.success('Account created successfully! Welcome to InterviewAI.', 'Registration Complete');
    } catch (err) {
      const msg = err.message || 'Registration failed. Please verify your details.';
      setFormError(msg);
      toast.error(msg, 'Registration Failed');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <AccountForm
      signup
      onSubmit={handleSubmit}
      pending={isSubmitting}
      error={formError}
      footer={(
        <GoogleSignInButton
          signup
          disabled={isSubmitting}
          onCredential={handleGoogleCredential}
          onError={(msg) => setFormError(msg)}
        />
      )}
    >
      <div className="account-names">
        <Field label="First name" autoComplete="given-name" value={firstName} onChange={setFirstName} />
        <Field label="Last name" autoComplete="family-name" value={lastName} onChange={setLastName} />
      </div>
      <Field label="Email address" type="email" autoComplete="email" placeholder="name@example.com" value={email} onChange={setEmail} />
      <Field label="Password" type="password" autoComplete="new-password" placeholder="At least 6 characters" value={password} onChange={setPassword} />
      <Field label="Confirm password" type="password" autoComplete="new-password" value={confirmPassword} onChange={setConfirmPassword} />
      <label className="account-consent">
        <input type="checkbox" required />
        I agree to let InterviewAI analyze my camera feed and voice for confidence indicators.
      </label>
    </AccountForm>
  );
};

export default RegisterPage;
