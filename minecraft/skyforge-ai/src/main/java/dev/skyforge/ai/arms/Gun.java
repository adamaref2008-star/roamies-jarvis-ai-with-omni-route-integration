package dev.skyforge.ai.arms;

/** The blasters a suit's forearm can turn into. The palm is the one every suit always had. */
public enum Gun {
   PALM("Palm blaster", "The suit's own. Four strengths, by how long you hold.", 0, 1),
   PRECISION("Precision", "Hold, then let go. Very long reach, dead straight.", 0.081F, 1.25F),
   PLASMA("Heavy plasma", "Hold, then let go. A slow ball that bursts on impact.", 0.085F, 0.7F),
   RAPID("Rapid repulsor", "Keep holding. Small fast shots until it runs hot.", 0.089F, 1.6F),
   PARTICLE("Particle cannon", "Hold to the end. Goes straight through everything.", 0.091F, 0.55F),
   BURST("Burst", "Let go and three shots follow, each with its own kick.", 0.096F, 1.35F),
   BEAM("Beam", "Keep holding. One steady line that never lets go.", 0.0375F, 0.9F);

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

   /** Fires for as long as it is held, instead of when it is let go. */
   public boolean steady() {
      return this == RAPID || this == BEAM;
   }

   /** The same message also tells everyone where a plasma ball burst. */
   public static final float BURST_OPEN = 0.0995F;

   public float mark(int level) {
      return this == PRECISION || this == PARTICLE ? mark + level * 0.001F : mark;
   }

   /** Which blaster fired a beam of this width, or null. */
   public static Gun of(float width) {
      for (Gun g : values()) {
         if (g != PALM && width > g.mark - 2.0E-4F && width < g.mark(3) + 2.0E-4F) {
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
