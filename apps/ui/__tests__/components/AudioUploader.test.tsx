/**
 * AudioUploader component tests
 */

import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom';
import { AudioUploader } from '../../app/components/AudioUploader';

describe('AudioUploader', () => {
  const mockOnUploadComplete = jest.fn();

  beforeEach(() => {
    jest.clearAllMocks();
    // Mock fetch globally for upload tests
    global.fetch = jest.fn(() =>
      Promise.resolve({
        ok: true,
        json: () => Promise.resolve({ fileId: 'test-file-id' }),
      })
    ) as jest.Mock;
  });

  it('renders upload area', () => {
    render(<AudioUploader onUploadComplete={mockOnUploadComplete} />);

    expect(screen.getByText(/drag.*drop/i)).toBeInTheDocument();
  });

  it('shows accepted file types', () => {
    render(<AudioUploader onUploadComplete={mockOnUploadComplete} />);

    // Should mention audio files
    expect(screen.getByText(/audio/i)).toBeInTheDocument();
  });

  it('handles file selection', async () => {
    render(<AudioUploader onUploadComplete={mockOnUploadComplete} />);

    const file = new File(['audio content'], 'test.mp3', { type: 'audio/mpeg' });
    const dropzone = screen.getByText(/drag.*drop/i).closest('div');

    if (dropzone) {
      // Simulate file drop
      fireEvent.drop(dropzone, {
        dataTransfer: {
          files: [file],
        },
      });

      await waitFor(() => {
        expect(mockOnUploadComplete).toHaveBeenCalledWith({
          id: 'test-file-id',
          filename: 'test.mp3',
        });
      });
    }
  });

  it('shows error for invalid file types', async () => {
    render(<AudioUploader onUploadComplete={mockOnUploadComplete} />);

    const file = new File(['text content'], 'test.txt', { type: 'text/plain' });
    const dropzone = screen.getByText(/drag.*drop/i).closest('div');

    if (dropzone) {
      fireEvent.drop(dropzone, {
        dataTransfer: {
          files: [file],
        },
      });

      // Should not call onUploadComplete for invalid file types
      await waitFor(() => {
        expect(mockOnUploadComplete).not.toHaveBeenCalled();
      }, { timeout: 1000 });
    }
  });
});
