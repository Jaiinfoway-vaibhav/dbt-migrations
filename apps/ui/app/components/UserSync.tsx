"use client";

import { useEffect } from 'react';
import { useUser } from '@clerk/nextjs';
import { useAppDispatch } from '@/lib/store/hooks';
import { setUser, clearUser, setLoaded } from '@/lib/store/slices/userSlice';

/**
 * Component that syncs Clerk user data to Redux store
 * This ensures all users have their own isolated UI state
 */
export function UserSync() {
  const { user, isSignedIn, isLoaded } = useUser();
  const dispatch = useAppDispatch();

  useEffect(() => {
    if (!isLoaded) {
      dispatch(setLoaded(false));
      return;
    }

    dispatch(setLoaded(true));

    if (isSignedIn && user) {
      // Sync Clerk user data to Redux
      dispatch(setUser({
        id: user.id,
        email: user.primaryEmailAddress?.emailAddress || null,
        firstName: user.firstName || null,
        lastName: user.lastName || null,
        fullName: user.fullName || null,
        imageUrl: user.imageUrl || null,
        username: user.username || null,
      }));
    } else {
      // Clear user data when signed out
      dispatch(clearUser());
    }
  }, [user, isSignedIn, isLoaded, dispatch]);

  // This component doesn't render anything
  return null;
}

