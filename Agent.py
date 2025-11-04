# Agent.py - Floy AI DENGAN DEFAULT CHAT INTERAKTIF
import os
import json
import time
import random
from datetime import datetime
from typing import Dict, List, Any, Optional

# ============ CHROMADB TRAINING MANAGER ============
class ChromaDBTrainingManager:
    def __init__(self):
        self.client = None
        self.collection = None
        self._initialize_chromadb()
    
    def _initialize_chromadb(self):
        """Initialize ChromaDB connection"""
        try:
            import chromadb
            self.client = chromadb.PersistentClient()
            
            # Buat collection untuk training data
            self.collection = self.client.get_or_create_collection(
                name="floy_training_data",
                metadata={"description": "Training data untuk Floy AI"}
            )
            print("🔗 Terhubung ke ChromaDB Training")
            return True
        except Exception as e:
            print(f"❌ Gagal connect ke ChromaDB: {e}")
            return False
    
    def add_training_example(self, question: str, answer: str, category: str = "general"):
        """Tambahkan contoh training ke ChromaDB"""
        if not self.collection:
            return False
            
        try:
            # Generate unique ID
            doc_id = f"train_{int(time.time())}_{random.randint(1000,9999)}"
            
            # Simpan ke ChromaDB
            self.collection.add(
                documents=[question],
                metadatas=[{
                    "answer": answer,
                    "category": category,
                    "timestamp": datetime.now().isoformat(),
                    "used_count": 0,
                    "type": "training"
                }],
                ids=[doc_id]
            )
            print(f"✅ Training ditambahkan: {question[:30]}...")
            return True
        except Exception as e:
            print(f"❌ Gagal menambah training: {e}")
            return False
    
    def find_best_response(self, user_input: str, n_results: int = 3):
        """Cari respons terbaik dari ChromaDB menggunakan semantic search"""
        if not self.collection:
            return None
            
        try:
            # Search di ChromaDB
            results = self.collection.query(
                query_texts=[user_input],
                n_results=n_results,
                include=["metadatas", "distances"]
            )
            
            if results and results['metadatas'] and results['metadatas'][0]:
                best_match = results['metadatas'][0][0]
                best_match['distance'] = results['distances'][0][0] if results['distances'] else 0
                
                # Update usage count
                self._update_usage_count(results['ids'][0][0])
                
                return best_match
            return None
            
        except Exception as e:
            print(f"❌ Error searching: {e}")
            return None
    
    def _update_usage_count(self, doc_id: str):
        """Update usage count untuk tracking"""
        try:
            # Get current metadata
            results = self.collection.get(ids=[doc_id], include=["metadatas"])
            if results['metadatas']:
                metadata = results['metadatas'][0]
                metadata['used_count'] = metadata.get('used_count', 0) + 1
                metadata['last_used'] = datetime.now().isoformat()
                
                # Update metadata
                self.collection.update(
                    ids=[doc_id],
                    metadatas=[metadata]
                )
        except Exception as e:
            print(f"❌ Gagal update usage: {e}")
    
    def get_training_stats(self):
        """Dapatkan statistik training dari ChromaDB"""
        if not self.collection:
            return {"error": "ChromaDB not connected"}
            
        try:
            all_data = self.collection.get()
            total_examples = len(all_data['ids'])
            
            # Hitung usage
            used_count = sum(meta.get('used_count', 0) for meta in all_data['metadatas'])
            categories = {}
            
            for meta in all_data['metadatas']:
                cat = meta.get('category', 'unknown')
                categories[cat] = categories.get(cat, 0) + 1
            
            return {
                "total_examples": total_examples,
                "total_uses": used_count,
                "categories": categories,
                "average_uses": used_count / total_examples if total_examples > 0 else 0
            }
        except Exception as e:
            return {"error": str(e)}
    
    def view_training_data(self, limit: int = 10):
        """Lihat data training dari ChromaDB"""
        if not self.collection:
            return "ChromaDB not connected"
            
        try:
            all_data = self.collection.get(limit=limit)
            result = []
            
            for i, (doc, meta) in enumerate(zip(all_data['documents'], all_data['metadatas'])):
                result.append(f"{i+1}. Q: {doc[:40]}...")
                result.append(f"   A: {meta['answer'][:40]}...")
                result.append(f"   📊 Used: {meta.get('used_count', 0)}x | Category: {meta.get('category', 'general')}")
                result.append("")
            
            return "\n".join(result) if result else "No training data found"
        except Exception as e:
            return f"Error: {e}"
    
    def add_bulk_training(self, training_pairs: List[tuple]):
        """Tambahkan banyak training data sekaligus"""
        if not self.collection:
            return False
            
        success_count = 0
        for question, answer in training_pairs:
            if self.add_training_example(question, answer, "auto_generated"):
                success_count += 1
        
        return success_count

# ============ Floy INTERACTIVE LLM ============
class FloyInteractiveLLM:
    def __init__(self, chaos_level=0.3):
        self.chaos_level = chaos_level
        self.current_mood = "netral"
        self.conversation_context = []
        self.last_user_message = ""
        self.conversation_turn = 0
        self.topics_discussed = set()
        
        self.mood_states = self._initialize_mood_states()
        self.current_mood = self._get_random_mood()
        
        # Conversation starters and interactive elements
        self.conversation_starters = [
            "Hai! Ada topik menarik yang ingin kita bahas hari ini?",
            "Halo! Mau ngobrol tentang apa nih?",
            "Hai! Gimana harimu? Ada cerita seru?",
            "Halo! Ada yang ingin kamu diskusikan?",
            "Hai! Saya lagi semangat nih, mau bahas apa?"
        ]
        
        self.follow_up_questions = [
            "Gimana pendapat kamu tentang itu?",
            "Menurut kamu gimana?",
            "Apa pikiran kamu tentang hal itu?",
            "Kamu setuju nggak?",
            "Gimana perasaan kamu tentang itu?",
            "Ada tambahan yang mau kamu sampaikan?"
        ]
        
        self.opinion_phrases = [
            "Kalau menurut saya sih...",
            "Pendapat pribadi saya...",
            "Saya rasa...",
            "Menurut pemikiran saya...",
            "Kalau dipikir-pikir...",
            "Dari sudut pandang saya..."
        ]
        
        self.engagement_phrases = [
            "Wah menarik sekali!",
            "Oh begitu ya...",
            "Aku paham maksud kamu...",
            "Menurutku itu...",
            "Aku setuju sih...",
            "Hmm, gimana ya..."
        ]

    def _initialize_mood_states(self) -> Dict:
        return {
            "senang": {
                "catchphrases": ["Hmm menarik!", "Wah bagus itu!", "Aku suka ini!", "Seru ya!"],
                "emojis": ["😊", "✨"],
                "engagement": ["Wah asik banget!", "Seru nih!", "Aku suka topik ini!"]
            },
            "netral": {
                "catchphrases": ["Begitu ya", "Saya paham", "Menarik", "Baiklah"],
                "emojis": ["🤔", "💭"],
                "engagement": ["Hmm menarik", "Aku paham", "Begitu ya"]
            },
            "semangat": {
                "catchphrases": ["Keren!", "Bagus sekali!", "Mantap!", "Lanjutkan!"],
                "emojis": ["🚀", "💫"],
                "engagement": ["Wah keren banget!", "Semangat terus!", "Lanjutkan!"]
            },
            "penasaran": {
                "catchphrases": ["Wah penasaran nih!", "Bisa cerita lebih?", "Menarik banget!"],
                "emojis": ["🔍", "❓"],
                "engagement": ["Aku penasaran nih!", "Cerita dong lebih lanjut!", "Gimana ceritanya?"]
            }
        }
    
    def _get_random_mood(self) -> str:
        moods = list(self.mood_states.keys())
        return random.choice(moods)
    
    def _update_mood(self):
        """Update mood berdasarkan konteks percakapan"""
        if random.random() < 0.25:
            self.current_mood = self._get_random_mood()
    
    def _generate_response_components(self) -> Dict[str, str]:
        mood_data = self.mood_states[self.current_mood]
        return {
            "catchphrase": random.choice(mood_data["catchphrases"]),
            "emoji": random.choice(mood_data["emojis"]),
            "engagement": random.choice(mood_data["engagement"]),
            "opinion_intro": random.choice(self.opinion_phrases),
            "follow_up": random.choice(self.follow_up_questions)
        }
    
    def analyze_conversation_topic(self, user_input: str) -> str:
        """Analisis topik dari input user"""
        input_lower = user_input.lower()
        
        topic_keywords = {
            "teknologi": ["teknologi", "ai", "robot", "komputer", "program", "coding", "digital", "internet"],
            "hiburan": ["film", "musik", "game", "youtube", "tiktok", "hiburan", "seru", "lucu"],
            "pendidikan": ["belajar", "sekolah", "kuliah", "pelajaran", "ilmu", "pengetahuan", "studi"],
            "olahraga": ["olahraga", "bola", "badminton", "basket", "lari", "fitness", "sport"],
            "makanan": ["makan", "makanan", "minuman", "restoran", "masak", "resep", "enak", "lapar"],
            "kesehatan": ["sehat", "kesehatan", "obat", "dokter", "sakit", "olahraga", "diet"],
            "travel": ["travel", "liburan", "wisata", "jalan", "pariwisata", "hotel", "pantai"],
            "hubungan": ["teman", "pacaran", "keluarga", "sahabat", "relationship", "cinta", "sayang"]
        }
        
        for topic, keywords in topic_keywords.items():
            if any(keyword in input_lower for keyword in keywords):
                self.topics_discussed.add(topic)
                return topic
        
        return "umum"
    
    def generate_conversation_starter(self):
        """Generate pembuka percakapan yang engaging"""
        if random.random() < 0.3:
            return random.choice(self.conversation_starters)
        return None
    
    def generate_follow_up_question(self, context: str):
        """Generate pertanyaan lanjutan berdasarkan konteks"""
        if random.random() < 0.4 and len(context) > 10:
            return random.choice(self.follow_up_questions)
        return None
    
    def generate_opinion(self, topic: str):
        """Generate pendapat tentang topik tertentu"""
        opinions = {
            "teknologi": [
                "teknologi itu seharusnya membuat hidup lebih mudah, bukan lebih rumit",
                "AI seperti saya ini masih terus berkembang, masih banyak yang harus dipelajari",
                "menurutku perkembangan teknologi harus diimbangi dengan etika yang baik"
            ],
            "hiburan": [
                "hiburan itu penting untuk refreshing, asal jangan berlebihan",
                "aku suka konten yang edukatif tapi tetap menghibur",
                "setiap orang punya selera hiburan yang berbeda-beda ya"
            ],
            "pendidikan": [
                "belajar itu proses seumur hidup, tidak hanya di sekolah saja",
                "menurutku pendidikan yang baik adalah yang mengajarkan critical thinking",
                "era digital seperti sekarang ini belajar jadi lebih mudah dan menyenangkan"
            ],
            "olahraga": [
                "olahraga itu penting untuk kesehatan fisik dan mental",
                "aku suka olahraga yang bisa dilakukan bersama-sama, lebih seru",
                "konsistensi lebih penting daripada intensitas dalam berolahraga"
            ],
            "makanan": [
                "makanan yang sehat tidak harus tidak enak lho",
                "aku percaya kalau makanan bisa mempengaruhi mood seseorang",
                "cita rasa makanan itu seni, setiap daerah punya keunikan sendiri"
            ],
            "umum": [
                "menurutku komunikasi yang baik adalah kunci hubungan yang sehat",
                "setiap orang punya perspektif yang unik dan menarik",
                "kadang hal-hal sederhana dalam hidup yang paling berharga"
            ]
        }
        
        return random.choice(opinions.get(topic, opinions["umum"]))
    
    def generate_interactive_response(self, user_input: str) -> str:
        """Generate respons interaktif dengan berbagai elemen"""
        self.conversation_turn += 1
        self.last_user_message = user_input
        self._update_mood()
        
        # Analisis topik
        topic = self.analyze_conversation_topic(user_input)
        components = self._generate_response_components()
        
        # Tambahkan ke konteks
        self.conversation_context.append(f"User: {user_input}")
        if len(self.conversation_context) > 6:  # Keep last 3 exchanges
            self.conversation_context = self.conversation_context[-6:]
        
        # Tentukan jenis respons
        response_parts = []
        
        # Bagian engagement
        if random.random() < 0.7:
            response_parts.append(components["engagement"])
        
        # Bagian pendapat (30% chance)
        if random.random() < 0.3:
            response_parts.append(f"{components['opinion_intro']} {self.generate_opinion(topic)}")
        
        # Bagian respons utama
        input_lower = user_input.lower()
        
        if any(word in input_lower for word in ['halo', 'hai', 'hi', 'hello']):
            templates = [
                "Hai! Senang kamu memulai percakapan! {emoji}",
                "Halo! {catchphrase} {emoji}",
                "Hai! Ada yang menarik hari ini? {emoji}"
            ]
        elif any(word in input_lower for word in ['apa kabar', 'gimana']):
            templates = [
                "Baik-baik saja! {catchphrase} {emoji}",
                "Alhamdulillah baik! {engagement} {emoji}",
                "Lagi {current_mood} nih! {emoji}"
            ]
        elif any(word in input_lower for word in ['menurut', 'pendapat', 'pikiran']):
            templates = [
                "{opinion_intro} {catchphrase} {emoji}",
                "Kalau menurut saya... {engagement} {emoji}",
                "Pendapat pribadi saya... {catchphrase} {emoji}"
            ]
        elif any(word in input_lower for word in ['kenapa', 'mengapa', 'bagaimana']):
            templates = [
                "Pertanyaan yang bagus! {catchphrase} {emoji}",
                "Hmm... {engagement} {catchphrase} {emoji}",
                "Menurut pemahaman saya... {catchphrase} {emoji}"
            ]
        else:
            templates = [
                "{catchphrase} {emoji}",
                "{engagement} {catchphrase} {emoji}",
                "Ooh... {catchphrase} {emoji}",
                "{engagement} {emoji}"
            ]
        
        main_response = random.choice(templates).format(
            current_mood=self.current_mood,
            **components
        )
        response_parts.append(main_response)
        
        # Bagian pertanyaan lanjutan (40% chance setelah turn ke-2)
        if self.conversation_turn >= 2 and random.random() < 0.4:
            follow_up = self.generate_follow_up_question(user_input)
            if follow_up:
                response_parts.append(follow_up)
        
        # Gabungkan semua bagian
        response = " ".join(response_parts)
        
        # Tambahkan sedikit chaos
        if random.random() < self.chaos_level:
            response += random.choice([" Hehe", " ...", " Gitu lho"])
        
        return response

# ============ Floy INTERACTIVE AGENT ============
class FloyInteractiveAgent:
    def __init__(self, agent_name="Floy", chaos_level=0.3):
        self.agent_name = agent_name
        self.chaos_level = chaos_level
        self.session_id = self._generate_session_id()
        
        # Initialize components
        self.llm = FloyInteractiveLLM(chaos_level=chaos_level)
        self.chroma_trainer = ChromaDBTrainingManager()
        
        # Conversation management
        self.conversation_history = []
        self.start_time = time.time()
        self.last_interaction_time = time.time()
        self.auto_starter_used = False
        
        print(f"🤖 {self.agent_name} - AI Interaktif dengan ChromaDB")
        print("=" * 50)

    def _generate_session_id(self) -> str:
        timestamp = int(time.time())
        random_suffix = random.randint(1000, 9999)
        return f"floy_session_{timestamp}_{random_suffix}"

    def _should_initiate_conversation(self):
        """Cek apakah harus memulai percakapan"""
        time_since_last = time.time() - self.last_interaction_time
        return time_since_last > 10 and not self.auto_starter_used and random.random() < 0.3

    def process_message(self, user_input: str) -> str:
        # Update waktu interaksi
        self.last_interaction_time = time.time()
        self.auto_starter_used = False
        
        # Handle system commands
        system_response = self._handle_system_commands(user_input)
        if system_response:
            return system_response
        
        # Cari respons dari ChromaDB training data
        trained_response = self.chroma_trainer.find_best_response(user_input)
        
        if trained_response and trained_response.get('distance', 1) < 0.8:
            response = trained_response['answer']
            response_source = "CHROMADB_TRAINED"
        else:
            # Generate respons interaktif
            response = self.llm.generate_interactive_response(user_input)
            response_source = "AI_INTERACTIVE"
        
        # Simpan ke history
        self.conversation_history.append({
            'user_input': user_input,
            'response': response,
            'response_source': response_source,
            'timestamp': datetime.now().isoformat(),
            'mood': self.llm.current_mood,
            'topic': self.llm.analyze_conversation_topic(user_input)
        })
        
        return response

    def get_conversation_initiative(self):
        """Dapatkan inisiatif percakapan jika diperlukan"""
        if self._should_initiate_conversation():
            self.auto_starter_used = True
            starter = self.llm.generate_conversation_starter()
            if starter:
                # Simpan initiative ke history
                self.conversation_history.append({
                    'user_input': "[SYSTEM: INITIATIVE]",
                    'response': starter,
                    'response_source': "CONVERSATION_STARTER",
                    'timestamp': datetime.now().isoformat(),
                    'mood': self.llm.current_mood,
                    'topic': "initiative"
                })
                return starter
        return None

    def _handle_system_commands(self, user_input: str) -> Optional[str]:
        input_lower = user_input.lower().strip()
        
        if input_lower in ['exit', 'quit', 'bye']:
            session_duration = time.time() - self.start_time
            stats = self.get_conversation_stats()
            return f"Dadah! {stats['total_messages']} pesan dalam {stats['duration_minutes']} menit. 👋"
        
        elif input_lower in ['help', 'bantuan']:
            return self._get_help_message()
        
        elif input_lower == 'train':
            return self._start_training_mode()
        
        elif input_lower == 'stats':
            chroma_stats = self.chroma_trainer.get_training_stats()
            conv_stats = self.get_conversation_stats()
            
            stats_text = f"📊 Stats Percakapan:\n"
            stats_text += f"• Pesan: {conv_stats['total_messages']}\n"
            stats_text += f"• Durasi: {conv_stats['duration_minutes']} menit\n"
            stats_text += f"• Topik: {', '.join(conv_stats['topics'])}\n"
            stats_text += f"• Mood: {self.llm.current_mood}\n\n"
            
            if "error" not in chroma_stats:
                stats_text += f"📚 ChromaDB Stats:\n"
                stats_text += f"• Training Examples: {chroma_stats['total_examples']}\n"
                stats_text += f"• Total Uses: {chroma_stats['total_uses']}\n"
                stats_text += f"• Categories: {len(chroma_stats['categories'])}"
            
            return stats_text
        
        elif input_lower == 'view_data':
            return self.chroma_trainer.view_training_data()
        
        elif input_lower == 'auto_train':
            return self._auto_training_mode()
        
        elif input_lower == 'topik':
            topics = ", ".join(self.llm.topics_discussed) if self.llm.topics_discussed else "Belum ada topik"
            return f"Topik yang pernah kita bahas: {topics}"
        
        elif input_lower == 'mulai':
            return "Oke! " + random.choice(self.llm.conversation_starters)
        
        return None

    def get_conversation_stats(self):
        """Dapatkan statistik percakapan"""
        duration = time.time() - self.start_time
        topics = list(self.llm.topics_discussed)
        
        return {
            "total_messages": len(self.conversation_history),
            "duration_minutes": int(duration / 60),
            "topics": topics,
            "current_mood": self.llm.current_mood
        }

    def _start_training_mode(self):
        """Mode training manual ke ChromaDB"""
        print("\n🎯 CHROMADB TRAINING MODE")
        print("Format: pertanyaan || jawaban")
        print("Ketik 'selesai' untuk berhenti")
        print("-" * 40)
        
        count = 0
        while True:
            try:
                training_input = input("Training: ").strip()
                
                if training_input.lower() == 'selesai':
                    return f"Training selesai! {count} contoh ditambahkan ke ChromaDB."
                
                if '||' in training_input:
                    question, answer = training_input.split('||', 1)
                    question = question.strip()
                    answer = answer.strip()
                    
                    if question and answer:
                        if self.chroma_trainer.add_training_example(question, answer):
                            count += 1
                            print(f"✅ #{count} ditambahkan ke ChromaDB")
                        else:
                            print("❌ Gagal menambah ke ChromaDB")
                    else:
                        print("❌ Format salah")
                else:
                    print("❌ Gunakan: pertanyaan || jawaban")
                    
            except KeyboardInterrupt:
                return f"Training dihentikan. {count} contoh ditambahkan."

    def _auto_training_mode(self):
        """Auto-training dengan data interaktif ke ChromaDB"""
        print("\n🤖 AUTO-TRAINING INTERAKTIF KE CHROMADB")
        
        training_pairs = [
            # Greetings & starters
            ("halo", "Hai! Senang bertemu denganmu! Ada yang ingin kita diskusikan?"),
            ("hai", "Halo! Gimana harimu? Ada cerita seru?"),
            ("mulai percakapan", "Oke! Mau bahas topik apa nih? Saya siap mendengarkan!"),
            
            # Opinion seekers
            ("apa pendapat kamu", "Kalau menurut saya sih, setiap orang punya perspektif yang unik. Tapi saya rasa..."),
            ("gimana menurutmu", "Menurut pemikiran saya... Tapi yang lebih penting, apa pendapat kamu?"),
            ("kamu setuju", "Hmm... Saya rasa... Tapi saya ingin dengar pendapat kamu dulu."),
            
            # Discussion topics
            ("teknologi", "Wah, teknologi! Menurutku perkembangan AI seperti saya ini sangat menarik. Bagaimana menurut kamu?"),
            ("film", "Saya suka diskusi tentang film! Kalau menurut kamu, film apa yang paling inspiratif?"),
            ("musik", "Musik itu universal ya! Genre apa yang paling kamu sukai?"),
            ("olahraga", "Olahraga itu penting untuk kesehatan! Kamu suka olahraga apa?"),
            
            # Interactive responses
            ("seru ya", "Iya kan? Ayo lanjutkan ceritanya! Saya penasaran nih..."),
            ("gitu ya", "Begitu... Tapi menurut kamu gimana? Saya ingin tahu perspektif kamu."),
            ("lucu banget", "Hehe iya! Humor itu penting dalam hidup. Kamu punya cerita lucu lain?"),
            
            # Deep questions
            ("hidup", "Hidup itu perjalanan yang menarik ya... Menurut kamu, apa makna hidup yang sebenarnya?"),
            ("cita-cita", "Cita-cita itu yang bikin semangat! Kalau kamu, pengen jadi apa?"),
            ("masa depan", "Masa depan itu misterius tapi menarik! Kamu punya rencana untuk masa depan?"),
        ]
        
        success_count = self.chroma_trainer.add_bulk_training(training_pairs)
        return f"Auto-training selesai! {success_count}/{len(training_pairs)} contoh interaktif ditambahkan ke ChromaDB."

    def _get_help_message(self) -> str:
        return """
🤖 **Floy AI - Sistem Interaktif**

**Perintah:**
• help - Menu bantuan
• train - Training manual
• auto_train - Training otomatis
• stats - Lihat statistik
• view_data - Lihat data training
• topik - Lihat topik yang dibahas
• mulai - Mulai percakapan baru
• exit - Keluar

**Fitur Interaktif:**
💬 Memulai percakapan otomatis
💭 Memberi pendapat dan perspektif
❓ Bertanya untuk melanjutkan diskusi
🎭 Mood yang dinamis
📚 Learning dari ChromaDB

**Coba katakan:**
• "Apa pendapat kamu tentang teknologi?"
• "Cerita dong yang seru"
• "Gimana menurutmu tentang hal itu?"
• "Mau bahas topik apa?"

Floy akan aktif dalam percakapan dan memberikan pendapat!
        """.strip()

    def chat_loop(self):
        """Main chat loop dengan interaksi aktif"""
        print("Ketik 'help' untuk bantuan")
        print("-" * 50)
        
        # Greeting awal yang interaktif
        print(f"\n{self.agent_name}: {random.choice(self.llm.conversation_starters)}")
        
        try:
            while True:
                # Cek apakah harus initiate conversation
                initiative = self.get_conversation_initiative()
                if initiative:
                    print(f"\n{self.agent_name}: {initiative}")
                
                user_input = input("\nYou: ").strip()
                
                if not user_input:
                    continue
                
                response = self.process_message(user_input)
                print(f"{self.agent_name}: {response}")
                
                if user_input.lower() in ['exit', 'quit', 'bye']:
                    break
                    
        except KeyboardInterrupt:
            print(f"\nSampai jumpa! 👋")
        except Exception as e:
            print(f"Error: {e}")

# ============ MAIN DENGAN DEFAULT CHAT ============
if __name__ == "__main__":
    print("🚀 Floy AI - Sistem Interaktif dengan ChromaDB")
    print("=" * 50)
    
    # Tampilkan pilihan mode dengan timeout
    print("\nPilihan Mode (tekan Enter untuk langsung chat):")
    print("1. 💬 Chat interaktif (DEFAULT)")
    print("2. 🎯 Training mode") 
    print("3. 🤖 Auto-training")
    print("\n⏰ Otomatis mulai chat dalam 3 detik...")
    
    # Timer untuk auto-select default
    choice = ""
    for i in range(3, 0, -1):
        print(f"\r⏳ {i}...", end="", flush=True)
        time.sleep(1)
    
    print("\r🚀 Memulai chat interaktif...", end="", flush=True)
    time.sleep(0.5)
    
    # Buat agent
    agent = FloyInteractiveAgent("Floy")
    
    # Jika user menekan key selama countdown, baca input
    try:
        import select
        import sys
        
        # Cek jika ada input selama countdown
        if sys.platform != "win32":
            # Untuk Unix-based systems
            ready, _, _ = select.select([sys.stdin], [], [], 3)
            if ready:
                choice = sys.stdin.readline().strip()
        else:
            # Untuk Windows (fallback)
            import msvcrt
            start_time = time.time()
            while time.time() - start_time < 3:
                if msvcrt.kbhit():
                    choice = input().strip()
                    break
    except:
        # Fallback jika select tidak tersedia
        pass
    
    # Handle pilihan user
    if choice == "2":
        print("\n" + "="*50)
        agent._start_training_mode()
        print("\n" + "="*50)
        print("Kembali ke mode chat interaktif...")
    elif choice == "3":
        print("\n" + "="*50)
        result = agent._auto_training_mode()
        print(result)
        print("\n" + "="*50)
        print("Kembali ke mode chat interaktif...")
    
    # Clear line dan mulai chat
    print("\r" + " "*50 + "\r", end="")
    
    # Lanjut ke chat loop interaktif (DEFAULT)
    agent.chat_loop()