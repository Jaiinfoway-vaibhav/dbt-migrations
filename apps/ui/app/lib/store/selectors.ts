import { RootState } from './store';

// User selectors
export const selectUser = (state: RootState) => state.user.user;
export const selectUserId = (state: RootState) => state.user.user?.id;
export const selectUserEmail = (state: RootState) => state.user.user?.email;
export const selectUserFullName = (state: RootState) => state.user.user?.fullName;
export const selectUserFirstName = (state: RootState) => state.user.user?.firstName;
export const selectUserLastName = (state: RootState) => state.user.user?.lastName;
export const selectUserImageUrl = (state: RootState) => state.user.user?.imageUrl;
export const selectUserUsername = (state: RootState) => state.user.user?.username;
export const selectIsSignedIn = (state: RootState) => state.user.isSignedIn;
export const selectIsLoaded = (state: RootState) => state.user.isLoaded;
export const selectIsLoading = (state: RootState) => state.user.isLoading;
export const selectUserError = (state: RootState) => state.user.error;

