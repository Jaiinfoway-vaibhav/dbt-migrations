# Redux Setup for User Context Management

This document describes the Redux setup implemented to ensure all users have their own isolated UI state.

## Overview

Redux has been integrated to manage user context throughout the application, replacing direct Clerk `useUser()` hook usage. This ensures:
- Each user has their own isolated UI state
- User data is centrally managed
- Better state management and debugging capabilities
- Consistent user context across all components

## Files Created

### 1. Redux Store Configuration
**File:** `apps/ui/app/lib/store/store.ts`

- Configures Redux store with user slice
- Sets up middleware for handling non-serializable Clerk user objects
- Exports TypeScript types for type-safe Redux usage

### 2. User Slice
**File:** `apps/ui/app/lib/store/slices/userSlice.ts`

- Defines user state structure
- Actions: `setUser`, `updateUser`, `clearUser`, `setLoading`, `setError`, `setLoaded`
- Manages user authentication state

### 3. Redux Hooks
**File:** `apps/ui/app/lib/store/hooks.ts`

- Typed hooks: `useAppDispatch` and `useAppSelector`
- Ensures type safety when using Redux

### 4. Selectors
**File:** `apps/ui/app/lib/store/selectors.ts`

- Pre-defined selectors for accessing user state
- Selectors: `selectUser`, `selectUserId`, `selectUserEmail`, `selectIsSignedIn`, etc.

### 5. User Sync Component
**File:** `apps/ui/app/components/UserSync.tsx`

- Syncs Clerk user data to Redux store
- Automatically updates Redux when Clerk user changes
- Ensures Redux state stays in sync with Clerk authentication

## Files Modified

### 1. Providers
**File:** `apps/ui/app/providers.tsx`

**Changes:**
- Added Redux `Provider` wrapper
- Added `UserSync` component to sync Clerk → Redux
- Maintains existing QueryClient and WebSocket providers

```typescript
<ReduxProvider store={store}>
  <QueryClientProvider client={queryClient}>
    <UserSync />
    <WebSocketProvider>{children}</WebSocketProvider>
  </QueryClientProvider>
</ReduxProvider>
```

### 2. Studio Page
**File:** `apps/ui/app/studio/page.tsx`

**Changes:**
- Replaced `useUser()` hook with Redux selectors
- Updated all `user?.id` references to `userId` from Redux
- Ensures user-specific data isolation

**Before:**
```typescript
const { isSignedIn, isLoaded, user } = useUser();
// ... use user?.id throughout
```

**After:**
```typescript
const user = useAppSelector(selectUser);
const userId = useAppSelector(selectUserId);
const isSignedIn = useAppSelector(selectIsSignedIn);
const isLoaded = useAppSelector(selectIsLoaded);
// ... use userId throughout
```

### 3. MessageList Component
**File:** `apps/ui/app/components/studio/chat/MessageList.tsx`

**Changes:**
- Replaced `useUser()` with Redux selector
- Uses `selectUserId` for current user ID

**Before:**
```typescript
const { user } = useUser();
const currentUserId = user?.id || "";
```

**After:**
```typescript
const currentUserId = useAppSelector(selectUserId) || "";
```

## Package Dependencies

Added to `package.json`:
- `@reduxjs/toolkit`: ^2.2.6
- `react-redux`: ^9.1.2

## Installation

Run the following command to install Redux dependencies:

```bash
cd apps/ui
npm install @reduxjs/toolkit react-redux
```

Or if using pnpm:

```bash
cd apps/ui
pnpm add @reduxjs/toolkit react-redux
```

## Usage in Components

### Accessing User Data

```typescript
import { useAppSelector } from '@/lib/store/hooks';
import { selectUserId, selectUser, selectIsSignedIn } from '@/lib/store/selectors';

function MyComponent() {
  const userId = useAppSelector(selectUserId);
  const user = useAppSelector(selectUser);
  const isSignedIn = useAppSelector(selectIsSignedIn);
  
  // Use userId, user, isSignedIn as needed
}
```

### Dispatching Actions

```typescript
import { useAppDispatch } from '@/lib/store/hooks';
import { updateUser, clearUser } from '@/lib/store/slices/userSlice';

function MyComponent() {
  const dispatch = useAppDispatch();
  
  // Update user data
  dispatch(updateUser({ firstName: 'John' }));
  
  // Clear user on logout
  dispatch(clearUser());
}
```

## Benefits

1. **User Isolation**: Each user's UI state is completely isolated
2. **Centralized State**: All user data managed in one place
3. **Type Safety**: Full TypeScript support with typed hooks and selectors
4. **Debugging**: Redux DevTools support for state inspection
5. **Performance**: Optimized re-renders with selector memoization
6. **Consistency**: Same user data available across all components

## Migration Checklist

- [x] Redux store setup
- [x] User slice created
- [x] UserSync component created
- [x] Providers updated
- [x] Studio page migrated
- [x] MessageList component migrated
- [ ] Header component (if uses user data)
- [ ] ShareModal component (if uses user data)
- [ ] NotificationCenter component (if uses user data)
- [ ] Other components using `useUser()`

## Testing

After setup, verify:
1. User data loads correctly on login
2. User data clears on logout
3. Each user sees only their own data
4. No state leakage between users
5. All user-specific features work correctly

## Notes

- Clerk authentication is still used for actual authentication
- Redux only manages the user context/state
- UserSync component automatically keeps Redux in sync with Clerk
- All existing functionality should work the same, just with Redux state management

