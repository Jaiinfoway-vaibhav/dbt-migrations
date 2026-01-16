import { createSelector } from '@reduxjs/toolkit';
import type { RootState } from '../store';

export const selectAgentBuilderMessages = (state: RootState) => 
  state.agentBuilder.messages;

export const selectAgentBuilderIsProcessing = (state: RootState) => 
  state.agentBuilder.isProcessing;

export const selectAgentBuilderState = (state: RootState) => 
  state.agentBuilder;
