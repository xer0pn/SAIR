
import React, { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { supabase } from '../services/supabaseClient';
import { Shield, Lock, User, ArrowRight, AlertCircle, Mail, UserPlus } from 'lucide-react';
import { toast } from 'react-toastify';

export const Signup: React.FC = () => {
    const [email, setEmail] = useState('');
    const [password, setPassword] = useState('');
    const [fullName, setFullName] = useState('');
    const [role, setRole] = useState('operator');
    const [isLoading, setIsLoading] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const navigate = useNavigate();

    const handleSignup = async (e: React.FormEvent) => {
        e.preventDefault();
        setIsLoading(true);
        setError(null);

        try {
            const { data, error } = await supabase.auth.signUp({
                email,
                password,
                options: {
                    data: {
                        full_name: fullName,
                        role: role
                    }
                }
            });

            if (error) {
                setError(error.message);
            } else {
                toast.success("Account created! Please check your email for verification.");
                navigate('/login');
            }
        } catch (err: any) {
            setError('An unexpected error occurred. Please try again.');
        } finally {
            setIsLoading(false);
        }
    };

    return (
        <div className="min-h-screen bg-[#020202] flex items-center justify-center p-4 relative overflow-hidden font-inter">
            {/* Abstract Background */}
            <div className="absolute inset-0">
                <div className="absolute top-[-20%] left-[-10%] w-[60%] h-[60%] bg-yellow-600/10 rounded-full blur-[150px]"></div>
                <div className="absolute bottom-[-10%] right-[-10%] w-[50%] h-[50%] bg-slate-800/20 rounded-full blur-[120px]"></div>
            </div>

            <div className="w-full max-w-md bg-[#0a0a0a] border border-white/10 p-10 rounded-3xl shadow-2xl relative z-10 backdrop-blur-3xl">
                <div className="text-center mb-10">
                    <div className="w-20 h-20 bg-black border border-white/10 rounded-2xl flex items-center justify-center mx-auto mb-6 shadow-[0_0_30px_rgba(250,204,21,0.1)] group">
                        <UserPlus className="w-10 h-10 text-yellow-400 object-contain group-hover:scale-110 transition-transform duration-500" />
                    </div>
                    <h1 className="text-3xl font-bold text-white tracking-tight">Create Account</h1>
                    <p className="text-slate-500 text-sm mt-2 font-medium">Request SAIR System Authorization</p>
                </div>

                {error && (
                    <div className="mb-6 p-4 bg-red-500/10 border border-red-500/20 rounded-xl flex items-center gap-3 text-red-400 text-sm animate-in fade-in slide-in-from-top-2">
                        <AlertCircle className="w-5 h-5 flex-shrink-0" />
                        <p>{error}</p>
                    </div>
                )}

                <form onSubmit={handleSignup} className="space-y-5">
                    <div className="space-y-2">
                        <label className="text-[10px] font-bold text-slate-400 uppercase tracking-widest">Full Name</label>
                        <div className="relative group">
                            <User className="absolute left-4 top-1/2 -translate-y-1/2 w-5 h-5 text-slate-500 group-focus-within:text-yellow-400 transition-colors" />
                            <input
                                type="text"
                                value={fullName}
                                onChange={(e) => setFullName(e.target.value)}
                                className="w-full bg-[#111] border border-white/10 text-white rounded-xl pl-12 pr-4 py-4 focus:ring-2 focus:ring-yellow-400/50 focus:border-yellow-400/50 outline-none transition-all placeholder:text-slate-700"
                                placeholder="John Doe"
                                required
                            />
                        </div>
                    </div>

                    <div className="space-y-2">
                        <label className="text-[10px] font-bold text-slate-400 uppercase tracking-widest">Email Address</label>
                        <div className="relative group">
                            <Mail className="absolute left-4 top-1/2 -translate-y-1/2 w-5 h-5 text-slate-500 group-focus-within:text-yellow-400 transition-colors" />
                            <input
                                type="email"
                                value={email}
                                onChange={(e) => setEmail(e.target.value)}
                                className="w-full bg-[#111] border border-white/10 text-white rounded-xl pl-12 pr-4 py-4 focus:ring-2 focus:ring-yellow-400/50 focus:border-yellow-400/50 outline-none transition-all placeholder:text-slate-700"
                                placeholder="email@example.com"
                                required
                            />
                        </div>
                    </div>

                    <div className="space-y-2">
                        <label className="text-[10px] font-bold text-slate-400 uppercase tracking-widest">Passcode</label>
                        <div className="relative group">
                            <Lock className="absolute left-4 top-1/2 -translate-y-1/2 w-5 h-5 text-slate-500 group-focus-within:text-yellow-400 transition-colors" />
                            <input
                                type="password"
                                value={password}
                                onChange={(e) => setPassword(e.target.value)}
                                className="w-full bg-[#111] border border-white/10 text-white rounded-xl pl-12 pr-4 py-4 focus:ring-2 focus:ring-yellow-400/50 focus:border-yellow-400/50 outline-none transition-all placeholder:text-slate-700"
                                placeholder="Minimum 6 characters"
                                required
                                minLength={6}
                            />
                        </div>
                    </div>

                    <div className="space-y-2">
                        <label className="text-[10px] font-bold text-slate-400 uppercase tracking-widest">Requested Role</label>
                        <select
                            value={role}
                            onChange={(e) => setRole(e.target.value)}
                            className="w-full bg-[#111] border border-white/10 text-white rounded-xl px-4 py-4 focus:ring-2 focus:ring-yellow-400/50 focus:border-yellow-400/50 outline-none transition-all"
                        >
                            <option value="operator">Operator (Monitoring)</option>
                            <option value="admin">Admin (Full Access)</option>
                        </select>
                    </div>

                    <button
                        type="submit"
                        disabled={isLoading}
                        className="w-full bg-yellow-400 hover:bg-yellow-300 text-black font-bold py-4 rounded-xl transition-all transform active:scale-[0.98] flex items-center justify-center shadow-[0_0_20px_rgba(250,204,21,0.2)] hover:shadow-[0_0_30px_rgba(250,204,21,0.4)] mt-4"
                    >
                        {isLoading ? (
                            <div className="w-5 h-5 border-2 border-black/30 border-t-black rounded-full animate-spin"></div>
                        ) : (
                            <>
                                Register Account
                                <ArrowRight className="w-5 h-5 ml-2" />
                            </>
                        )}
                    </button>
                </form>

                <div className="mt-6 text-center">
                    <p className="text-slate-500 text-xs">
                        Already authorized?{' '}
                        <Link to="/login" className="text-yellow-400 hover:text-yellow-300 font-bold transition-colors">
                            Initialize Session
                        </Link>
                    </p>
                </div>

                <div className="mt-8 pt-8 border-t border-white/5 text-center">
                    <p className="text-xs text-slate-600 flex items-center justify-center font-mono">
                        <Shield className="w-3 h-3 mr-2" />
                        SECURE REGISTRATION CHANNEL
                    </p>
                </div>
            </div>
        </div>
    );
};
