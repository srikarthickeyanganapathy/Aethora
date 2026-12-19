# MOM TV 2.0.0-dev.4

Unpublished CPU-only development build for Windows x64 and Android. The Windows host is unsigned. The Android app uses the same local development key as dev.3.

## Start here

1. Quit the old Windows tray host. Extract the **Windows-Qwen** ZIP into a folder you control. Keep **MOM-TV-Voice/qwen.gguf** beside the EXE in its original subfolder. Running the EXE alone uses the compact voice assistant.
2. Install the matching dev.4 APK. Connect on the same trusted Wi-Fi. Existing dev.3 phone approvals can be reused.
3. Open **Watch → Hands-free**. Keep the panel visible and wait for Listening between requests. The microphone stops when you close the panel, leave the app or go 90 seconds without an accepted command. Nearby speech can trigger controls.
4. Highlight a built-in app on TV Home. Try “rendavathu app open pannunga”, “இதுக்கு வலது பக்கம் இருக்குறது போடு”, or “open the one after this”. App positions follow the displayed order. A custom website or local file picker cannot be launched by position.
5. While a video plays, ask “இது என்ன பாட்டு?” The phone shows the current supported service, playback state and media title when the website provides them. Try “konjam niruthittu vai” and “அடுத்தது போடு”. Next is intended for YouTube TV.

The offline assistant cannot log in, read arbitrary pixels, identify performers by sound, bypass consent or operate every website. Streaming and search still require the internet. See the [phone and Live Screen setup](dev-3.md) for permissions.

## CPU and memory

Tamil and English speech recognition and the multilingual command classifier run locally. Common controls avoid the larger model. When interpretation is needed, the phone shows **Thinking offline**, the current app and elapsed time. MOM TV runs [Qwen3-1.7B](https://huggingface.co/Qwen/Qwen3-1.7B) via the [Unsloth Q4_K_M conversion](https://huggingface.co/unsloth/Qwen3-1.7B-GGUF) and [llama.cpp](https://github.com/ggml-org/llama.cpp/releases/tag/b13504). Qwen is pretrained and used with a constrained command vocabulary. No personal recordings were used for training.

The model runs in a short-lived, below-normal-priority process. It uses one inference thread for detected video playback or fewer than six logical CPUs, otherwise two. The 512-token context and four output tokens bound generation. It needs 2,600 MiB of reported free physical RAM and skips new calls while Live Screen is connected. The compact voice controls remain available. On a memory-constrained machine, use the standard EXE alone. The optional Whisper Large pack from dev.3 can still be used but increases memory demand.

A Core i5 with integrated graphics can use the x64 CPU path. Actual latency depends on the CPU generation, RAM, cooling and other workloads. We have not measured an i5. No dedicated GPU or cloud inference account is required.

## Privacy and control

MOM TV sends no screenshots to Qwen. The prompt includes a normalized request, the supported site, the selected built-in app or playback state and the command choices. Media titles are displayed directly, never included as instructions. Windows process inspection tools may see the normalized request in the local command line. Avoid dictating private information. Only supported actions can run and the TV state is checked again after model inference. When uncertain, use **Speak** to review a suggestion.
