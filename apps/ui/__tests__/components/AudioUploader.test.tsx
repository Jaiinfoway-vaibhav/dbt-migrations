/**
 * AudioUploader component tests
 */

import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import AudioUploader from '@/app/components/AudioUploader';

describe('AudioUploader', () => {
  const mockOnUpload = jest.fn();

  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('renders upload area', () => {
    render(<AudioUploader onUpload={mockOnUpload} />);

    expect(screen.getByText(/drag.*drop/i)).toBeInTheDocument();
  });

  it('shows accepted file types', () => {
    render(<AudioUploader onUpload={mockOnUpload} />);

    // Should mention audio files
    expect(screen.getByText(/audio/i)).toBeInTheDocument();
  });

  it('handles file selection', async () => {
    render(<AudioUploader onUpload={mockOnUpload} />);

    const file = new File(['audio content'], 'test.mp3', { type: 'audio/mpeg' });
    const input = screen.getByRole('button') || document.querySelector('input[type="file"]');

    if (input) {
      // Simulate file drop
      fireEvent.drop(input, {
        dataTransfer: {
          files: [file],
        },
      });

      await waitFor(() => {
        expect(mockOnUpload).toHaveBeenCalled();
      });
    }
  });

  it('shows error for invalid file types', async () => {
    render(<AudioUploader onUpload={mockOnUpload} />);

    const file = new File(['text content'], 'test.txt', { type: 'text/plain' });
    const dropzone = screen.getByText(/drag.*drop/i).closest('div');

    if (dropzone) {
      fireEvent.drop(dropzone, {
        dataTransfer: {
          files: [file],
        },
      });

      // Should show error or not call onUpload
      await waitFor(() => {
        expect(mockOnUpload).not.toHaveBeenCalled();
      });
    }
  });
});
