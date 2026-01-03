import { createSlice, PayloadAction } from '@reduxjs/toolkit';
import type { User } from '@clerk/nextjs/server';

export interface UserState {
  user: {
    id: string | null;
    email: string | null;
    firstName: string | null;
    lastName: string | null;
    fullName: string | null;
    imageUrl: string | null;
    username: string | null;
  } | null;
  isSignedIn: boolean;
  isLoaded: boolean;
  isLoading: boolean;
  error: string | null;
}

const initialState: UserState = {
  user: null,
  isSignedIn: false,
  isLoaded: false,
  isLoading: false,
  error: null,
};

const userSlice = createSlice({
  name: 'user',
  initialState,
  reducers: {
    setUser: (state, action: PayloadAction<{
      id: string;
      email: string | null;
      firstName: string | null;
      lastName: string | null;
      fullName: string | null;
      imageUrl: string | null;
      username: string | null;
    }>) => {
      state.user = action.payload;
      state.isSignedIn = true;
      state.isLoaded = true;
      state.isLoading = false;
      state.error = null;
    },
    updateUser: (state, action: PayloadAction<Partial<{
      email: string | null;
      firstName: string | null;
      lastName: string | null;
      fullName: string | null;
      imageUrl: string | null;
      username: string | null;
    }>>) => {
      if (state.user) {
        state.user = { ...state.user, ...action.payload };
      }
    },
    clearUser: (state) => {
      state.user = null;
      state.isSignedIn = false;
      state.isLoaded = true;
      state.isLoading = false;
      state.error = null;
    },
    setLoading: (state, action: PayloadAction<boolean>) => {
      state.isLoading = action.payload;
    },
    setError: (state, action: PayloadAction<string | null>) => {
      state.error = action.payload;
      state.isLoading = false;
    },
    setLoaded: (state, action: PayloadAction<boolean>) => {
      state.isLoaded = action.payload;
    },
  },
});

export const { setUser, updateUser, clearUser, setLoading, setError, setLoaded } = userSlice.actions;
export default userSlice.reducer;

