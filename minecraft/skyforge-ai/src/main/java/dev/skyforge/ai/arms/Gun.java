package dev.skyforge.ai.arms;

/** The blasters a suit's forearm can turn into. The palm is the one every suit always had. */
public enum Gun {
   PALM("Palm blaster", "The suit's own. Four strengths, by how long you hold.", 0, 1),
   PRECISION("Precision", "Hold, then let go. Very long reach, dead straight.", 0.081F, 1.25F),
   PLASMA("Heavy plasma", "Hold, then let go. A slow ball that bursts on impact.", 0.085F, 0.7F),
   RAPID("Rapid repulsor", "Keep holding. Small fast shots until it runs hot.", 0.089F, 1.6F),
   PARTICLE("Particle cannon", "Hold to the end. Goes straight through everything.", 0.091F, 0.55F),
   BURST("Burst", "Let go and three shots follow, each with its own kick.", 0.096F, 1.35F),
   BEAM("Beam", "Keep holding. One steady line that never lets go.", 0.0375F, 0.9F),
   // what any of them can turn into
   CANNON("Arm cannon", "Hold, then let go. Slow and very heavy, and it hits what stands next to it.", 0.105F, 0.45F),
   BLADE("Energy blade", "Strike with an empty hand. Hold fire to block.", -1, 1.15F),
   DUAL("Twin blasters", "Splits in two. Keep holding and both arms take turns.", 0.111F, 1.45F),
   BARRELS("Rotary barrels", "Keep holding. Spins up, empties itself, cools, goes on.", 0.113F, 0.75F),
   FLOAT("Floating guns", "Comes off the arm and hovers round you. Keep holding to fire all three.", 0.115F, 1.2F),
   TWIN("Twin blades", "One on each arm. Five quick strikes, the last with both. Hold fire to block.", -1, 1.3F),
   WARD("Blade and shield", "Hold fire and the shield takes nearly everything. The second strike is the shield itself.", -1, 0.95F),
   BOW("Energy bow", "Hold, then let go. Drawn all the way, two more arrows find targets of their own.", 0.1165F, 1.4F);

   /** How many are blasters of their own; the rest are forms one turns into. */
   public static final int OWN = 7, FORMS = 8;

   public final String label, about;
   /** A shot says which blaster it came from by the width of its beam; the strength, 0 to 3, is added in thousandths. */
   final float mark;
   /** How high its machinery sounds. */
   public final float voice;

   Gun(String label, String about, float mark, float voice) {
      this.label = label;
      this.about = about;
      this.mark = mark;
      this.voice = voice;
   }

   public boolean form() {
      return ordinal() >= OWN;
   }

   /** Something to strike with. */
   public boolean edged() {
      return this == BLADE || this == TWIN || this == WARD;
   }

   /** It is on both arms. */
   public boolean paired() {
      return this == DUAL || this == TWIN || this == WARD;
   }

   /** Fires for as long as it is held, instead of when it is let go. */
   public boolean steady() {
      return this == RAPID || this == BEAM || edged() || this == DUAL || this == BARRELS || this == FLOAT;
   }

   /** The same message also tells everyone where a plasma ball burst. */
   public static final float BURST_OPEN = 0.0995F;

   /** Lightning that jumps from one body to the next. */
   public static final float JUMP = 0.0205F;

   public float mark(int level) {
      return this == PRECISION || this == PARTICLE || this == CANNON || this == BOW ? mark + level * 0.001F : mark;
   }

   /** Which blaster fired a beam of this width, or null. */
   public static Gun of(float width) {
      for (Gun g : values()) {
         if (g != PALM && !g.edged() && width > g.mark - 2.0E-4F && width < g.mark(3) + 2.0E-4F) {
            return g;
         }
      }
      return null;
   }

   public int level(float width) {
      return Math.max(0, Math.min(3, Math.round((width - mark) * 1000)));
   }

   /** The one somebody means by "the plasma one", or null. */
   public static Gun named(String what) {
      String w = what.toLowerCase(java.util.Locale.ROOT);
      for (String[] one : new String[][]{{"shield", "WARD"}, {"ward", "WARD"}, {"bow", "BOW"}, {"twin blade", "TWIN"}, {"twin sword", "TWIN"}, {"dual blade", "TWIN"}, {"dual sword", "TWIN"}, {"two blade", "TWIN"}, {"two sword", "TWIN"}, {"arm cannon", "CANNON"}, {"blade", "BLADE"}, {"sword", "BLADE"}, {"twin", "DUAL"}, {"dual", "DUAL"}, {"two", "DUAL"}, {"barrel", "BARRELS"}, {"gatling", "BARRELS"}, {"float", "FLOAT"}, {"hover", "FLOAT"}}) {
         if (w.contains(one[0])) {
            return valueOf(one[1]);
         }
      }
      for (Gun g : values()) {
         for (String part : (g.label + " " + g.name()).toLowerCase(java.util.Locale.ROOT).split(" ")) {
            if (!part.equals("blaster") && !part.equals("heavy") && !part.equals("cannon") && w.contains(part)) {
               return g;
            }
         }
      }
      return null;
   }
}
