package dev.skyforge.ai.arms;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import net.minecraft.util.Mth;
import net.minecraft.util.RandomSource;

/**
 * What a nano suit's weapons are put together from. One part per slot, each with something it is good at and something it costs. A part that makes no sense on the weapon
 * that is out counts as the plain one there, so no choice can leave anyone with a weapon that doesn't work.
 */
public enum Parts {
   BARREL(Slot.BARREL, "Standard", "Nothing added, nothing lost."),
   SHORT(Slot.BARREL, "Compact", "Ready again sooner and cooler, but it doesn't reach as far."),
   LONG(Slot.BARREL, "Extended", "Reaches much further and straighter. Fills more slowly."),
   HEAVY(Slot.BARREL, "Heavy", "Hits a quarter harder. Hotter, and slower between shots."),
   SPLIT(Slot.BARREL, "Split", "Two lighter shots go off to the sides of every one."),

   CELL(Slot.CHAMBER, "Standard", "Nothing added, nothing lost."),
   QUICK(Slot.CHAMBER, "Quick cell", "Full in two thirds of the time, a little weaker."),
   LARGE(Slot.CHAMBER, "Large cell", "Much harder hits. Slow to fill, and thirsty."),
   TWIN(Slot.CHAMBER, "Twin cells", "Every second shot is ready at once."),

   COOLER(Slot.COOLING, "Standard", "Nothing added, nothing lost."),
   FINS(Slot.COOLING, "Fins", "A quarter less heat, a little less reach."),
   COOLANT(Slot.COOLING, "Coolant", "Close to half the heat, for a fifth more power."),
   OPEN(Slot.COOLING, "Open housing", "Sheds its heat twice as fast between shots."),

   MUZZLE(Slot.MUZZLE, "Standard", "Nothing added, nothing lost."),
   FOCUS(Slot.MUZZLE, "Focus lens", "Further and tighter, a little hotter."),
   ARC(Slot.MUZZLE, "Arc", "What you hit passes half of it on to whoever stands nearby."),
   GRAVITON(Slot.MUZZLE, "Graviton", "Drags everything around towards where you hit."),
   SHOCK(Slot.MUZZLE, "Concussion", "Throws what it hits much further back."),

   STABLE(Slot.CORE, "Stable", "A slow even pulse. It always does the same."),
   HIGH(Slot.CORE, "High output", "Stronger, brighter, and it uses more power."),
   FINE(Slot.CORE, "Precision", "Hardly any light, hardly any spread, little heat."),
   OVER(Slot.CORE, "Overdrive", "A third stronger and half again as hot. Slow to fill."),
   ODD(Slot.CORE, "Experimental", "Nobody knows what the next shot will be: weak, or far too strong."),
   WILD(Slot.CORE, "Unstable", "Half again as strong. Now and then it only spits."),

   SIGHTS(Slot.AIM, "Open sights", "You aim."),
   MARK(Slot.AIM, "Marker", "Marks what you are about to hit, and how far off it is."),
   GUIDE(Slot.AIM, "Guided", "Shots bend a little towards the marked creature. Never towards players.");

   public enum Slot {
      BARREL("Barrel"), CHAMBER("Chamber"), COOLING("Cooling"), MUZZLE("Muzzle"), CORE("Core"), AIM("Aiming");

      public final String label;

      Slot(String label) {
         this.label = label;
      }

      public List<Parts> all() {
         List<Parts> out = new ArrayList<>();
         for (Parts p : Parts.values()) {
            if (p.slot == this) {
               out.add(p);
            }
         }
         return out;
      }
   }

   public final Slot slot;
   public final String label, about;

   Parts(Slot slot, String label, String about) {
      this.slot = slot;
      this.label = label;
      this.about = about;
   }

   /** Which of its slot's parts this is, 0 being the plain one. */
   public int index() {
      int n = 0;
      for (Parts p : values()) {
         if (p == this) {
            return n;
         }
         if (p.slot == slot) {
            n++;
         }
      }
      return 0;
   }

   /** The part chosen for a slot: three bits each. */
   public static Parts in(int bits, Slot slot) {
      int want = bits >> slot.ordinal() * 3 & 7;
      Parts plain = null;
      for (Parts p : values()) {
         if (p.slot == slot) {
            plain = plain == null ? p : plain;
            if (want-- == 0) {
               return p;
            }
         }
      }
      return plain;
   }

   public int into(int bits) {
      int at = slot.ordinal() * 3;
      return bits & ~(7 << at) | index() << at;
   }

   /** Can this go on that weapon? The plain parts always can. */
   public boolean fits(Gun g) {
      if (index() == 0) {
         return true;
      }
      if (g == Gun.PALM) {
         return false;
      }
      if (g.edged()) {
         return slot == Slot.CORE;
      }
      return switch (this) {
         case SPLIT -> g != Gun.BEAM && g != Gun.PLASMA && g != Gun.PARTICLE && g != Gun.CANNON && g != Gun.FLOAT && g != Gun.BOW;
         case SHORT, LONG, HEAVY -> g != Gun.FLOAT && g != Gun.BOW;
         case FOCUS, ARC, GRAVITON, SHOCK -> g != Gun.FLOAT;
         case QUICK, TWIN -> !g.steady();
         default -> true;
      };
   }

   /** The one somebody means by "the long barrel" or "overdrive core", or null. */
   public static Parts named(String what) {
      String w = what.toLowerCase(Locale.ROOT);
      boolean plain = w.contains("standard") || w.contains("normal") || w.contains("plain");
      for (Slot s : Slot.values()) {
         if (plain && w.contains(s.label.toLowerCase(Locale.ROOT))) {
            return in(0, s);
         }
      }
      for (String[] one : new String[][]{{"extended", "LONG"}, {"long", "LONG"}, {"compact", "SHORT"}, {"short", "SHORT"}, {"split", "SPLIT"}, {"heavy", "HEAVY"}, {"quick", "QUICK"}, {"fast cell", "QUICK"}, {"large", "LARGE"},
         {"big", "LARGE"}, {"twin cell", "TWIN"}, {"double", "TWIN"}, {"fin", "FINS"}, {"coolant", "COOLANT"}, {"open housing", "OPEN"}, {"focus", "FOCUS"}, {"lens", "FOCUS"}, {"arc", "ARC"}, {"lightning", "ARC"}, {"grav", "GRAVITON"},
         {"concuss", "SHOCK"}, {"shock", "SHOCK"}, {"high output", "HIGH"}, {"unstable", "WILD"}, {"stable", "STABLE"}, {"precision", "FINE"}, {"overdrive", "OVER"}, {"experiment", "ODD"}, {"open sight", "SIGHTS"}, {"marker", "MARK"}, {"guide", "GUIDE"},
         {"aim assist", "GUIDE"}}) {
         if (w.contains(one[0])) {
            return valueOf(one[1]);
         }
      }
      return null;
   }

   /** A weapon with its parts on. Everything that isn't said here is as the weapon has it. */
   public record Build(Gun gun, int bits) {
      public Parts part(Slot s) {
         Parts p = in(bits, s);
         return p.fits(gun) ? p : in(0, s);
      }

      public boolean has(Parts p) {
         return part(p.slot) == p;
      }

      /** One number from each part that says something about it. */
      private float all(float shorter, float longer, float heavy, float split, float quick, float large, float twin, float fins, float coolant, float focus, float high, float fine, float over, float wild) {
         float k = switch (part(Slot.BARREL)) {
            case SHORT -> shorter;
            case LONG -> longer;
            case HEAVY -> heavy;
            case SPLIT -> split;
            default -> 1;
         };
         k *= switch (part(Slot.CHAMBER)) {
            case QUICK -> quick;
            case LARGE -> large;
            case TWIN -> twin;
            default -> 1;
         };
         k *= switch (part(Slot.COOLING)) {
            case FINS -> fins;
            case COOLANT -> coolant;
            default -> 1;
         };
         k *= has(FOCUS) ? focus : 1;
         return k * switch (part(Slot.CORE)) {
            case HIGH -> high;
            case FINE -> fine;
            case OVER -> over;
            case WILD -> wild;
            default -> 1;
         };
      }

      public float hurt() {
         return all(0.95F, 1, 1.25F, 0.85F, 0.85F, 1.3F, 1, 1, 1, 1.05F, 1.15F, 0.95F, 1.35F, 1.5F);
      }

      public float reach() {
         return all(0.55F, 1.4F, 1, 1, 1, 1, 1, 0.9F, 1, 1.2F, 1, 1.15F, 1, 1);
      }

      public float heat() {
         return all(0.85F, 1, 1.25F, 1.1F, 1, 1.1F, 1, 0.75F, 0.55F, 1.1F, 1.1F, 0.85F, 1.5F, 1.1F);
      }

      public float cost() {
         return all(1, 1, 1.1F, 1.25F, 0.9F, 1.35F, 1.15F, 1, 1.2F, 1, 1.25F, 1, 1.3F, 0.9F);
      }

      /** How quickly it fills. */
      public float fill() {
         return all(1.2F, 0.85F, 1, 1, 1.5F, 0.75F, 1, 1, 1, 1, 1.1F, 1, 0.8F, 1);
      }

      public float wait_() {
         return all(0.75F, 1, 1.25F, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1);
      }

      public float spread() {
         return all(1.3F, 0.4F, 1, 1, 1, 1, 1, 1, 1, 0.4F, 1, 0.2F, 1, 1.3F);
      }

      /** What this very shot comes to. */
      public float roll(RandomSource dice) {
         return hurt() * (has(ODD) ? Mth.lerp(dice.nextFloat(), 0.7F, 1.65F) : 1);
      }

      public boolean spits(RandomSource dice) {
         return has(WILD) && dice.nextFloat() < 0.11F;
      }
   }
}
