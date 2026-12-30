package dev.skyforge.ai.forge;

import dev.skyforge.client.SuitModel;
import dev.skyforge.suit.Suit;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.world.entity.EquipmentSlot;

/** The raised parts of the nano suits: guards on Nova, fins on Tempest, a hood and tails on Umbra, and the four studs round the core on all. */
public final class NanoBody {
   private static final List<Shape.Plate> NOVA = new ArrayList<>(), TEMPEST = new ArrayList<>(), UMBRA = new ArrayList<>(), APOGEE = new ArrayList<>();

   private NanoBody() {
   }

   private static void add(List<Shape.Plate> to, String on, double x, double y, double z, double w, double h, double d, char paint, boolean both) {
      to.add(new Shape.Plate(on, (float)x, (float)y, (float)z, (float)w, (float)h, (float)d, paint, 0, 0, 0, both));
   }

   static {
      for (List<Shape.Plate> k : List.of(NOVA, TEMPEST, UMBRA)) {
         add(k, "body", -2.5, 1, -3.7, 1.5, 1.5, 1, 'p', true);
         add(k, "body", -2.5, 4, -3.7, 1.5, 1.5, 1, 'p', true);
         add(k, "legs", -1.5, 7, -3, 3, 4, 1, 's', true);
      }
      // Nova: square guards and a small pack
      add(NOVA, "head", -5.4, -6, -2, 1, 4, 4, 's', true);
      add(NOVA, "head", -4, -9.4, -5, 3, 1, 3, 'p', true);
      add(NOVA, "arms", -2.8, -3, -2.5, 4.5, 2, 5, 's', true);
      add(NOVA, "arms", -3.2, 4, -2, 1, 4, 4, 's', true);
      add(NOVA, "body", -3.5, 1, 2.2, 2, 6, 1, 's', true);
      add(NOVA, "body", -1, 1, 2.2, 2, 8, 1.5, 'p', false);
      add(NOVA, "legs", -1.5, 4, -3, 3, 2, 1, 'a', true);
      // Tempest: fins, all pointing back
      add(TEMPEST, "head", -0.5, -10.4, -3, 1, 2, 8, 's', false);
      add(TEMPEST, "head", -5.4, -6, 0, 1, 2, 6, 'a', true);
      add(TEMPEST, "arms", -3.2, -3, -2, 1, 3, 6, 's', true);
      add(TEMPEST, "arms", -2.2, -3, -2.5, 4, 1, 5, 'p', true);
      add(TEMPEST, "arms", -3, 4, 1, 1, 5, 3, 's', true);
      add(TEMPEST, "body", -3.5, 1, 2.2, 1, 7, 3, 's', true);
      add(TEMPEST, "body", -0.5, 1, 2.2, 1, 8, 2, 'a', false);
      add(TEMPEST, "legs", -0.5, 7, 2, 1, 4, 2, 'a', true);
      // Umbra: a square hood and two tails
      add(UMBRA, "head", -5, -9.5, -5.5, 10, 1, 6, 'p', false);
      add(UMBRA, "head", -5.5, -9, -5.5, 1, 9, 6, 'p', true);
      add(UMBRA, "head", -4, -9, 4.2, 8, 9, 1, 's', false);
      add(UMBRA, "arms", -3, -3, -2.5, 5, 1, 5, 's', true);
      add(UMBRA, "arms", -3, 5, -2, 1, 4, 4, 's', true);
      add(UMBRA, "body", -4, 11, 2.3, 3, 8, 0.5, 'p', true);
      // Apogee: an orbit round the crown with a small moon on it, bands on the limbs and a ringed planet on the back
      add(APOGEE, "body", -2.5, 1, -3.7, 1.5, 1.5, 1, 'p', true);
      add(APOGEE, "body", -2.5, 4, -3.7, 1.5, 1.5, 1, 'p', true);
      add(APOGEE, "head", -6, -11, -6.2, 12, 0.8, 0.8, 's', false);
      add(APOGEE, "head", -6, -11, 5.4, 12, 0.8, 0.8, 's', false);
      add(APOGEE, "head", -6, -11, -5.4, 0.8, 0.8, 10.8, 's', true);
      add(APOGEE, "head", 4.9, -11.7, -6.9, 2.2, 2.2, 2.2, 'g', false);
      add(APOGEE, "arms", -2.8, -3, -2.5, 4.5, 2, 5, 'p', true);
      add(APOGEE, "arms", -3.2, -3.8, -1.5, 3, 1, 3, 's', true);
      add(APOGEE, "arms", -2.7, 3, -2.7, 5.4, 1, 5.4, 's', true);
      add(APOGEE, "arms", -2.7, 8, -2.7, 5.4, 1, 5.4, 's', true);
      add(APOGEE, "body", -2, 1.5, 2.6, 4, 5, 1.6, 'a', false);
      add(APOGEE, "body", -2.5, 2, 2.6, 5, 4, 1.4, 'a', false);
      add(APOGEE, "body", -5, 3.6, 2.8, 10, 0.8, 2, 's', false);
      add(APOGEE, "legs", -1.5, 4, -3, 3, 2, 1, 's', true);
      add(APOGEE, "legs", -1.5, 7, -3, 3, 4, 1, 'p', true);
      add(APOGEE, "legs", -0.5, 7, -3.4, 1, 4, 1, 's', true);
   }

   public static void dress(SuitModel m, Suit suit, EquipmentSlot slot, String art) {
      ScratchModel.dress(m, slot, art.equals("apogee") ? APOGEE : suit == Suit.TEMPEST ? TEMPEST : suit == Suit.UMBRA ? UMBRA : NOVA, null);
   }

   /** What sits on the chest while the suit is folded away: one of the four studs that hold the core. */
   public static net.minecraft.client.model.geom.ModelPart leaf() {
      var p = new net.minecraft.client.model.geom.ModelPart(new ArrayList<>(), new java.util.HashMap<>());
      ScratchModel.leaf(p, new Shape.Plate("body", 1, 0.75F, -0.5F, 1.5F, 1.5F, 1, 's', 0, 0, 0, false));
      return p;
   }
}
