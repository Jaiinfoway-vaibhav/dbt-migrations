import { AppDispatch } from '@/lib/store/store';
import {
  openModal,
  setCustomizationType,
  setPendingGeneration,
  setAudioConfig,
  setVideoConfig,
} from '@/lib/store/slices/studioModalsSlice';

export const createContentHandlers = (dispatch: AppDispatch) => {
  const handleItemClickFromStudio = (label: string) => {
    console.log('[Content Handler] Item clicked:', label);
    
    if (label === 'Mind Map') {
      dispatch(openModal('showArchitecture'));
    } else {
      // For other items, open customization modal
      dispatch(setCustomizationType(label));
      dispatch(openModal('showCustomization'));
    }
  };

  const handleGenerateContent = (config: any, label?: string) => {
    const generationLabel = label || '';
    console.log('[Content Handler] Generating with config:', config, 'for:', generationLabel);
    
    dispatch(setPendingGeneration(generationLabel));
    dispatch(closeModal('showCustomization'));

    // Store config for Audio/Video and open their views
    if (generationLabel === 'Audio Overview') {
      const formatMap: Record<string, string> = {
        'Deep Dive': 'deep_dive',
        'Brief': 'brief',
        'Critique': 'critique',
        'Debate': 'debate',
      };
      const languageMap: Record<string, string> = {
        'English': 'en-US',
        'Spanish': 'es-ES',
        'French': 'fr-FR',
      };
      const audioConfigFormatted = {
        format: formatMap[config.format] || config.format?.toLowerCase().replace(' ', '_') || 'deep_dive',
        language: languageMap[config.language] || config.language || 'en-US',
        length: config.length?.toLowerCase() || 'default',
        custom_topic: config.topic || undefined,
      };
      dispatch(setAudioConfig(audioConfigFormatted));
      setTimeout(() => {
        console.log('[Content Handler] Opening Audio view with config:', audioConfigFormatted);
        dispatch(openModal('showAudio'));
      }, 300);
    } else if (generationLabel === 'Video Overview') {
      const detailMap: Record<string, string> = {
        'Concise': 'concise',
        'Standard': 'standard',
        'Detailed': 'detailed',
      };
      const videoConfigFormatted = {
        orientation: config.orientation?.toLowerCase() || 'landscape',
        detail_level: detailMap[config.detail] || config.detail?.toLowerCase() || 'standard',
        custom_focus: config.topic || undefined,
      };
      dispatch(setVideoConfig(videoConfigFormatted));
      setTimeout(() => {
        console.log('[Content Handler] Opening Video view with config:', videoConfigFormatted);
        dispatch(openModal('showVideo'));
      }, 300);
    }

    setTimeout(() => dispatch(setPendingGeneration(undefined)), 100);
  };

  return {
    handleItemClickFromStudio,
    handleGenerateContent,
  };
};

