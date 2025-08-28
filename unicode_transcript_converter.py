#!/usr/bin/env python3
"""
Unicode Transcript Converter

Converts Unicode escape sequences in Deepgram JSON to actual Hindi characters
and creates a clean transcript.

Usage:
    python unicode_transcript_converter.py input.json output.txt
"""

import argparse
import json
import re
import sys
from pathlib import Path


def decode_unicode_escapes(text: str) -> str:
    """
    Convert Unicode escape sequences like \\u0905 to actual characters.
    """
    # Handle both \\u and \u patterns
    def replace_unicode(match):
        unicode_code = match.group(1)
        try:
            return chr(int(unicode_code, 16))
        except ValueError:
            return match.group(0)  # Return original if conversion fails
    
    # Replace \\uXXXX patterns
    text = re.sub(r'\\u([0-9a-fA-F]{4})', replace_unicode, text)
    
    # Also handle raw \uXXXX patterns (in case they exist)
    text = re.sub(r'\\u([0-9a-fA-F]{4})', replace_unicode, text)
    
    return text


def extract_transcript_from_json(json_data: dict) -> str:
    """
    Extract the main transcript text from Deepgram JSON.
    """
    try:
        # Get the main transcript
        transcript = json_data['results']['channels'][0]['alternatives'][0]['transcript']
        return transcript
    except (KeyError, IndexError, TypeError):
        print("Error: Could not find transcript in JSON structure", file=sys.stderr)
        return ""


def clean_and_format_transcript(text: str) -> str:
    """
    Clean up the transcript and format it properly.
    """
    # Remove extra whitespace
    text = re.sub(r'\s+', ' ', text)
    
    # Fix spacing around punctuation
    text = re.sub(r'\s+([,.;:!?])', r'\1', text)  # Remove space before punctuation
    text = re.sub(r'([,.;:!?])(\S)', r'\1 \2', text)  # Add space after punctuation
    
    # Split into sentences for better formatting
    sentences = re.split(r'([.!?]+)', text)
    
    formatted_sentences = []
    current_sentence = ""
    
    for part in sentences:
        if re.match(r'[.!?]+', part):
            current_sentence += part
            if current_sentence.strip():
                formatted_sentences.append(current_sentence.strip())
            current_sentence = ""
        else:
            current_sentence += part
    
    # Add any remaining text
    if current_sentence.strip():
        formatted_sentences.append(current_sentence.strip())
    
    # Group sentences into paragraphs (every 3-4 sentences)
    paragraphs = []
    current_paragraph = []
    
    for sentence in formatted_sentences:
        if sentence:
            current_paragraph.append(sentence)
            if len(current_paragraph) >= 3:
                paragraphs.append(' '.join(current_paragraph))
                current_paragraph = []
    
    # Add remaining sentences
    if current_paragraph:
        paragraphs.append(' '.join(current_paragraph))
    
    # Join paragraphs with double line breaks
    return '\n\n'.join(paragraphs)


def process_json_file(input_file: Path, output_file: Path):
    """
    Main processing function.
    """
    try:
        # Load JSON file
        print(f"Loading JSON file: {input_file}")
        with open(input_file, 'r', encoding='utf-8') as f:
            json_data = json.load(f)
        
        # Extract transcript
        print("Extracting transcript...")
        raw_transcript = extract_transcript_from_json(json_data)
        
        if not raw_transcript:
            print("No transcript found in JSON file", file=sys.stderr)
            return False
        
        print(f"Raw transcript length: {len(raw_transcript)} characters")
        
        # Decode Unicode escapes
        print("Converting Unicode escape sequences...")
        decoded_transcript = decode_unicode_escapes(raw_transcript)
        
        # Clean and format
        print("Cleaning and formatting transcript...")
        final_transcript = clean_and_format_transcript(decoded_transcript)
        
        # Save to output file
        output_file.parent.mkdir(parents=True, exist_ok=True)
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(final_transcript)
        
        print(f"Saved clean transcript to: {output_file}")
        print(f"Final transcript length: {len(final_transcript)} characters")
        
        # Show preview
        preview_length = 300
        print(f"\nPreview (first {preview_length} characters):")
        print("-" * 50)
        print(final_transcript[:preview_length])
        if len(final_transcript) > preview_length:
            print("...")
        print("-" * 50)
        
        return True
        
    except FileNotFoundError:
        print(f"Error: Input file not found: {input_file}", file=sys.stderr)
        return False
    except json.JSONDecodeError as e:
        print(f"Error: Invalid JSON format: {e}", file=sys.stderr)
        return False
    except Exception as e:
        print(f"Error processing file: {e}", file=sys.stderr)
        return False


def main():
    parser = argparse.ArgumentParser(
        description="Convert Unicode escape sequences in Deepgram JSON to actual Hindi characters"
    )
    parser.add_argument("input_json", help="Input Deepgram JSON file")
    parser.add_argument("output_txt", nargs='?', help="Output text file (default: auto-generated)")
    
    args = parser.parse_args()
    
    input_file = Path(args.input_json)
    
    # Auto-generate output filename if not provided
    if args.output_txt:
        output_file = Path(args.output_txt)
    else:
        output_file = input_file.with_suffix('.txt')
        output_file = output_file.with_name(f"{output_file.stem}_unicode_converted.txt")
    
    print(f"Input: {input_file}")
    print(f"Output: {output_file}")
    print("=" * 60)
    
    success = process_json_file(input_file, output_file)
    
    if success:
        print("\n✅ Conversion completed successfully!")
    else:
        print("\n❌ Conversion failed!")
        sys.exit(1)


if __name__ == "__main__":
    main()

