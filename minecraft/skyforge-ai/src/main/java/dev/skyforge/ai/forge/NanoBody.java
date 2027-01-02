package dev.skyforge.ai.forge;

import dev.skyforge.client.SuitModel;
import dev.skyforge.suit.Suit;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.world.entity.EquipmentSlot;

/** The raised parts of the nano suits: guards on Nova, fins on Tempest, a hood and tails on Umbra, and the four studs round the core on all. */
public final class NanoBody {
   private static final List<Shape.Plate> NOVA = new ArrayList<>(), TEMPEST = new ArrayList<>(), UMBRA = new ArrayList<>(), APOGEE = new ArrayList<>(), AURELIAN = new ArrayList<>();

   private NanoBody() {
   }

   private static void add(List<Shape.Plate> to, String on, double x, double y, double z, double w, double h, double d, char paint, boolean both) {
      to.add(new Shape.Plate(on, (float)x, (float)y, (float)z, (float)w, (float)h, (float)d, paint, 0, 0, 0, both));
   }

   private static void tilt(String on, double x, double y, double z, double w, double h, double d, char paint, boolean both, double rx, double ry, double rz) {
      AURELIAN.add(new Shape.Plate(on, (float)x, (float)y, (float)z, (float)w, (float)h, (float)d, paint, (float)rx, (float)ry, (float)rz, both));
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
      add(NOVA, "arms", -3.1, -0.9, -2.8, 4.8, 2, 5.6, 's', true);
      add(NOVA, "arms", -3.2, 4, -2, 1, 4, 4, 's', true);
      add(NOVA, "body", -3.5, 1, 2.2, 2, 6, 1, 's', true);
      add(NOVA, "body", -1, 1, 2.2, 2, 8, 1.5, 'p', false);
      add(NOVA, "legs", -1.5, 4, -3, 3, 2, 1, 'a', true);
      // Tempest: fins, all pointing back
      add(TEMPEST, "head", -0.5, -10.4, -3, 1, 2, 8, 's', false);
      add(TEMPEST, "head", -5.4, -6, 0, 1, 2, 6, 'a', true);
      add(TEMPEST, "arms", -3.6, -1.4, -2, 1, 3, 6, 's', true);
      add(TEMPEST, "arms", -2.8, -1.1, -2.7, 4.4, 1, 5.4, 'p', true);
      add(TEMPEST, "arms", -3, 4, 1, 1, 5, 3, 's', true);
      add(TEMPEST, "body", -3.5, 1, 2.2, 1, 7, 3, 's', true);
      add(TEMPEST, "body", -0.5, 1, 2.2, 1, 8, 2, 'a', false);
      add(TEMPEST, "legs", -0.5, 7, 2, 1, 4, 2, 'a', true);
      // Umbra: a square hood and two tails
      add(UMBRA, "head", -5, -9.5, -5.5, 10, 1, 6, 'p', false);
      add(UMBRA, "head", -5.5, -9, -5.5, 1, 9, 6, 'p', true);
      add(UMBRA, "head", -4, -9, 4.2, 8, 9, 1, 's', false);
      add(UMBRA, "arms", -3.1, -1.2, -2.7, 4.6, 1, 5.4, 's', true);
      add(UMBRA, "arms", -3, 5, -2, 1, 4, 4, 's', true);
      add(UMBRA, "body", -4, 11, 2.3, 3, 8, 0.5, 'p', true);
      // Apogee: plates in tiers over a body of night sky, which shows at every joint, with thin lights between them.
      // The orbit round the crown and its small moon
      add(APOGEE, "head", -6, -11, -6.2, 12, 0.8, 0.8, 's', false);
      add(APOGEE, "head", -6, -11, 5.4, 12, 0.8, 0.8, 's', false);
      add(APOGEE, "head", 5.2, -11, -5.4, 0.8, 0.8, 10.8, 's', true);
      add(APOGEE, "head", 5, -11.3, -6.5, 1.4, 1.4, 1.4, 'a', true);
      add(APOGEE, "head", 5, -11.3, 5.1, 1.4, 1.4, 1.4, 'a', true);
      add(APOGEE, "head", 4.6, -12, -7, 2.4, 2.4, 2.4, 'g', false);
      // Helmet: a brow with a crest, open cheeks round the visor, swept sides
      add(APOGEE, "head", -4.2, -9.2, -5.6, 8.4, 1.3, 1.2, 'p', false);
      add(APOGEE, "head", -1, -9.8, -6, 2, 2.3, 1.4, 's', false);
      add(APOGEE, "head", -0.5, -9.1, -6.2, 1, 1, 0.4, 'g', false);
      add(APOGEE, "head", 2.4, -8.6, -5.9, 1.6, 0.7, 0.8, 's', true);
      add(APOGEE, "head", 3.4, -4.6, -5.7, 1.5, 3, 1.2, 'p', true);
      add(APOGEE, "head", 2.2, -2, -5.8, 2.4, 1.7, 1.2, 'p', true);
      add(APOGEE, "head", -1.3, -1.6, -6, 2.6, 1.6, 1.2, 's', false);
      add(APOGEE, "head", 1.5, -0.9, -6.1, 0.5, 0.5, 0.5, 'g', true);
      add(APOGEE, "head", 4.4, -7.8, -4.4, 0.9, 1.5, 9, 'p', true);
      add(APOGEE, "head", 4.4, -5.9, -1.6, 1, 3.1, 3, 'p', true);
      add(APOGEE, "head", 4.4, -5.9, 1.8, 0.9, 2.2, 2.6, 'p', true);
      add(APOGEE, "head", 4.8, -6.4, -3, 0.8, 0.6, 8, 's', true);
      add(APOGEE, "head", 4.8, -5.2, -1, 0.9, 1.7, 0.6, 'g', true);
      add(APOGEE, "head", 4.8, -5.2, 0.2, 0.9, 1.7, 0.6, 'g', true);
      add(APOGEE, "head", 4.4, -2.4, -3.4, 0.9, 2, 7.6, 'p', true);
      add(APOGEE, "head", 4.7, -1.9, -2.4, 0.8, 0.9, 3.4, 's', true);
      add(APOGEE, "head", -1, -9.8, -4.4, 2, 1.1, 9.4, 's', false);
      add(APOGEE, "head", -0.4, -10.05, -2.6, 0.8, 0.5, 1.8, 'g', false);
      add(APOGEE, "head", -0.4, -10.05, 0.8, 0.8, 0.5, 1.8, 'g', false);
      add(APOGEE, "head", 1.5, -9.35, -4, 2.7, 0.8, 2.4, 'p', true);
      add(APOGEE, "head", 1.5, -9.35, -1.2, 2.7, 0.8, 2.4, 'p', true);
      add(APOGEE, "head", 1.5, -9.35, 1.6, 2.7, 0.8, 2.4, 'p', true);
      add(APOGEE, "head", -1, -8.8, 4.3, 2, 4.4, 1.1, 's', false);
      add(APOGEE, "head", 1.4, -8.4, 4.3, 2.9, 2, 0.9, 'p', true);
      add(APOGEE, "head", 1.4, -6, 4.3, 2.9, 1.9, 0.9, 'p', true);
      add(APOGEE, "head", 1, -3.7, 4.3, 3, 1.7, 1, 'p', true);
      add(APOGEE, "head", 1.4, -1.7, 4.3, 2.4, 1.4, 0.8, 's', true);
      add(APOGEE, "head", -0.4, -3.8, 4.3, 0.8, 2.8, 0.9, 'g', false);
      // Chest: four studs round the core, a plated breast, ribs that narrow to the waist
      add(APOGEE, "body", 1.1, 1, -3.9, 1.5, 1.5, 1.2, 's', true);
      add(APOGEE, "body", 1.1, 4.6, -3.9, 1.5, 1.5, 1.2, 's', true);
      add(APOGEE, "body", 1.2, -0.4, -3.5, 2.9, 1.2, 1.2, 'p', true);
      add(APOGEE, "body", 2.8, 1, -3.7, 1.6, 1.9, 1.2, 'p', true);
      add(APOGEE, "body", 2.8, 3.1, -3.6, 1.6, 1.7, 1.1, 'p', true);
      add(APOGEE, "body", 2.7, 5, -3.5, 1.5, 1.1, 1, 'p', true);
      add(APOGEE, "body", 3.5, 1.4, -4, 0.7, 3, 0.6, 's', true);
      add(APOGEE, "body", 1.3, 2.9, -3.5, 1.1, 0.35, 0.8, 'g', true);
      add(APOGEE, "body", 1.3, 4, -3.5, 1.1, 0.35, 0.8, 'g', true);
      add(APOGEE, "body", 0.9, 6.4, -3.4, 3.1, 1, 1, 'p', true);
      add(APOGEE, "body", -0.7, 6.3, -3.7, 1.4, 1.15, 1, 's', false);
      add(APOGEE, "body", 1.4, 7.4, -3.05, 2, 0.3, 0.6, 'g', true);
      add(APOGEE, "body", 0.9, 7.7, -3.3, 2.8, 1, 1, 'p', true);
      add(APOGEE, "body", -0.6, 7.6, -3.6, 1.2, 1.15, 1, 's', false);
      add(APOGEE, "body", 1.4, 8.7, -3.05, 1.6, 0.3, 0.6, 'g', true);
      add(APOGEE, "body", 0.9, 9, -3.2, 2.5, 1, 1, 'p', true);
      add(APOGEE, "body", -0.5, 8.9, -3.5, 1, 1.15, 1, 's', false);
      add(APOGEE, "body", 3.8, 1.2, -1.8, 0.75, 2.6, 3.6, 'p', true);
      add(APOGEE, "body", 3.8, 4.1, -1.8, 0.75, 2, 3.6, 'p', true);
      add(APOGEE, "body", 3.8, 6.4, -1.8, 0.75, 1.4, 3.6, 'p', true);
      add(APOGEE, "body", 3.8, 8.1, -1.8, 0.75, 1.4, 3.6, 'p', true);
      // Belt, buckle and hip boxes
      add(APOGEE, "body", -4.4, 10.4, -3.2, 8.8, 1.2, 6.4, 'p', false);
      add(APOGEE, "body", -1.2, 10, -3.8, 2.4, 2, 1.2, 's', false);
      add(APOGEE, "body", -0.5, 10.5, -4, 1, 1, 0.5, 'g', false);
      add(APOGEE, "body", 1.7, 10.6, -3.5, 1.6, 0.8, 0.6, 's', true);
      add(APOGEE, "body", 3.7, 9.9, -1.4, 1.3, 2.3, 2.8, 's', true);
      add(APOGEE, "body", 4.8, 10.6, -0.5, 0.4, 0.9, 1, 'g', true);
      add(APOGEE, "body", -1.2, 10.1, 2.6, 2.4, 1.8, 1, 's', false);
      // A round planet in its ring for a pack, shoulder blades and a spine
      add(APOGEE, "body", -2, 1.2, 2.4, 4, 5.6, 1.8, 'a', false);
      add(APOGEE, "body", -2.8, 2, 2.4, 5.6, 4, 1.8, 'a', false);
      add(APOGEE, "body", -2, 2, 4, 4, 4, 0.9, 'a', false);
      add(APOGEE, "body", -1.2, 2.8, 4.7, 2.4, 2.4, 0.7, 's', false);
      add(APOGEE, "body", -0.6, 3.4, 5.2, 1.2, 1.2, 0.5, 'g', false);
      add(APOGEE, "body", -5.4, 3.6, 3, 2.4, 0.8, 1.4, 's', false);
      add(APOGEE, "body", 3, 3.6, 3, 2.4, 0.8, 1.4, 's', false);
      add(APOGEE, "body", -4.6, 3.6, 4.2, 9.2, 0.8, 1.6, 's', false);
      add(APOGEE, "body", 2.9, 0.4, 2.3, 1.4, 2.6, 1.1, 'p', true);
      add(APOGEE, "body", 2.9, 4.8, 2.3, 1.4, 1.5, 1, 'p', true);
      add(APOGEE, "body", 2.2, 0.6, 2.4, 0.5, 0.5, 1.1, 'g', true);
      add(APOGEE, "body", -0.8, 7.1, 2.3, 1.6, 1, 1.4, 's', false);
      add(APOGEE, "body", 1, 7.1, 2.3, 3, 1, 1, 'p', true);
      add(APOGEE, "body", -0.8, 8.3, 2.3, 1.6, 1, 1.4, 's', false);
      add(APOGEE, "body", 1, 8.3, 2.3, 2.7, 1, 1, 'p', true);
      add(APOGEE, "body", 1.4, 9.4, 2.3, 1.8, 0.35, 0.8, 'g', true);
      // Arms: a shoulder in three tiers, split upper arm, bare elbow, a cuff with rings of light, a lamp in the palm
      add(APOGEE, "arms", -3.1, -0.9, -2.9, 4.5, 2.4, 5.8, 'p', true);
      add(APOGEE, "arms", -3.6, -1.4, -2.1, 3.2, 1.2, 4.2, 's', true);
      add(APOGEE, "arms", -3.5, 1.6, -2.6, 3, 1.1, 5.2, 'p', true);
      add(APOGEE, "arms", -3.7, 0.1, -1.6, 0.8, 1.1, 3.2, 's', true);
      add(APOGEE, "arms", -3.9, 0.4, -0.5, 0.5, 0.6, 1, 'g', true);
      add(APOGEE, "arms", -2.2, -0.3, -3.2, 2.6, 1.2, 0.6, 's', true);
      add(APOGEE, "arms", -2.2, -0.3, 2.6, 2.6, 1.2, 0.6, 's', true);
      add(APOGEE, "arms", -1.9, 3, -3.05, 1.7, 1.9, 0.9, 's', true);
      add(APOGEE, "arms", 0.1, 3, -3.05, 1.7, 1.9, 0.9, 'p', true);
      add(APOGEE, "arms", -1.9, 3, 2.15, 1.7, 1.9, 0.9, 's', true);
      add(APOGEE, "arms", 0.1, 3, 2.15, 1.7, 1.9, 0.9, 'p', true);
      add(APOGEE, "arms", -3, 3, -1.9, 0.9, 1.9, 1.8, 's', true);
      add(APOGEE, "arms", -3, 3, 0.1, 0.9, 1.9, 1.8, 's', true);
      add(APOGEE, "arms", -1.1, 5.1, 2.2, 2.2, 1.5, 1.2, 'p', true);
      add(APOGEE, "arms", -0.4, 5.5, 3.1, 0.8, 0.7, 0.5, 'g', true);
      add(APOGEE, "arms", -2.95, 6.9, -2.9, 5.4, 1.2, 5.8, 'p', true);
      add(APOGEE, "arms", -2.75, 8.1, -2.7, 5.2, 0.35, 5.4, 'g', true);
      add(APOGEE, "arms", -3.1, 8.45, -3, 5.5, 1.1, 6, 'p', true);
      add(APOGEE, "arms", -2.75, 9.55, -2.7, 5.2, 0.35, 5.4, 'g', true);
      add(APOGEE, "arms", -2.95, 9.9, -2.9, 5.4, 0.9, 5.8, 's', true);
      add(APOGEE, "arms", -3.8, 6.6, -0.9, 1.1, 3.9, 1.8, 's', true);
      add(APOGEE, "arms", -4, 7.3, -0.3, 0.4, 2.2, 0.6, 'g', true);
      add(APOGEE, "arms", -1, 7.1, -3.4, 2, 2.3, 0.7, 's', true);
      add(APOGEE, "arms", -1, 7.1, 2.7, 2, 2.3, 0.7, 's', true);
      add(APOGEE, "arms", -3, 11, -2.5, 0.8, 1.4, 1.5, 'p', true);
      add(APOGEE, "arms", -3, 11, -0.8, 0.8, 1.4, 1.5, 'p', true);
      add(APOGEE, "arms", -3, 11, 0.9, 0.8, 1.4, 1.5, 'p', true);
      add(APOGEE, "arms", -0.9, 12, -0.9, 1.8, 0.5, 1.8, 'g', true);
      // Legs: split thighs, a stepped knee, ribbed shins and calves, heavy boots with a light in each sole
      add(APOGEE, "legs", -1.8, 0.8, -3.1, 1.6, 2, 1, 's', true);
      add(APOGEE, "legs", 0, 0.8, -3.1, 1.7, 2, 1, 'p', true);
      add(APOGEE, "legs", -1.7, 3, -3.2, 3.3, 1, 1, 'p', true);
      add(APOGEE, "legs", -2.95, 0.5, -2, 0.9, 1.6, 4, 'p', true);
      add(APOGEE, "legs", -2.95, 2.3, -1.7, 0.9, 1.6, 3.4, 's', true);
      add(APOGEE, "legs", -3.1, 1.1, -0.4, 0.4, 0.5, 0.8, 'g', true);
      add(APOGEE, "legs", -1.7, 0.8, 2.1, 3.3, 1.5, 1, 'p', true);
      add(APOGEE, "legs", -1.7, 2.5, 2.1, 3.3, 1.3, 1, 's', true);
      add(APOGEE, "legs", -1.6, 4.2, -3.5, 3.1, 1.8, 1.4, 's', true);
      add(APOGEE, "legs", -0.8, 4.5, -3.9, 1.5, 1.2, 0.6, 'a', true);
      add(APOGEE, "legs", -2.9, 4.4, -0.8, 0.8, 1.4, 1.6, 's', true);
      add(APOGEE, "legs", -3, 4.8, -0.3, 0.3, 0.6, 0.6, 'g', true);
      add(APOGEE, "legs", -1.8, 6.4, -3.1, 3.5, 1, 1.1, 'p', true);
      add(APOGEE, "legs", -1.7, 7.6, -3.15, 3.3, 1, 1.1, 'p', true);
      add(APOGEE, "legs", -1.6, 8.8, -3.2, 3.1, 1, 1.1, 'p', true);
      add(APOGEE, "legs", -0.5, 6.3, -3.6, 1, 3.6, 0.9, 's', true);
      add(APOGEE, "legs", -2.95, 6.4, -2, 0.9, 1.5, 4, 'p', true);
      add(APOGEE, "legs", -2.95, 8.1, -1.8, 0.9, 1.5, 3.6, 'p', true);
      add(APOGEE, "legs", -3.2, 6.9, -0.8, 0.6, 2.2, 1.6, 's', true);
      add(APOGEE, "legs", -1.7, 6.3, 2, 3.3, 1.5, 1.5, 'p', true);
      add(APOGEE, "legs", -1.4, 8.2, 2, 2.7, 1.3, 1.2, 's', true);
      add(APOGEE, "legs", -1, 7.8, 2, 1.9, 0.4, 1.1, 'g', true);
      add(APOGEE, "legs", -2.75, 10.1, -3, 4.6, 1.2, 5.9, 'p', true);
      add(APOGEE, "legs", -1.7, 10.7, -3.9, 3.4, 1.5, 1.4, 's', true);
      add(APOGEE, "legs", -1, 10.2, 2.6, 2, 1.7, 0.9, 's', true);
      add(APOGEE, "legs", -3, 10.4, -0.7, 0.4, 0.6, 1.4, 'g', true);
      add(APOGEE, "legs", -1, 12.1, -1.2, 1.9, 0.45, 2.4, 'g', true);
   }

   static {
      // Aurelian: close plates that follow the body, dark metal at every joint, and nothing that sticks out
      tilt("head", -1, -9.15, -5.1, 2, 0.5, 9.6, 's', false, 0, 0, 0);
      tilt("head", 1.2, -9, -4.7, 3, 0.45, 8.8, 'p', true, 0, 0, 5);
      tilt("head", -3.7, -8.7, -5.55, 7.4, 1.2, 0.9, 'p', false, -9, 0, 0);
      tilt("head", 3.75, -7.4, -5.3, 0.8, 1.5, 0.8, 'p', true, 0, 0, 0);
      tilt("head", 2.9, -3.4, -5.4, 1.5, 2.4, 0.8, 'p', true, 0, -6, 0);
      tilt("head", -1.6, -1.2, -5.5, 3.2, 1.2, 1, 'd', false, -10, 0, 0);
      tilt("head", 1.5, -1.1, -5.55, 2, 1.2, 1.1, 'd', true, -6, -8, 0);
      tilt("head", 4.4, -8.3, -4.2, 0.65, 3.4, 8.4, 'p', true, 0, 0, -3);
      tilt("head", 4.5, -4.7, -4.3, 0.6, 3.9, 4.6, 'p', true, 0, 0, 2);
      tilt("head", 4.45, -4.5, 0.7, 0.55, 3.6, 3.6, 'p', true, 0, 0, 0);
      tilt("head", 5, -5.3, -0.9, 0.45, 1.9, 1.9, 'd', true, 0, 0, 0);
      tilt("head", 5.2, -4.85, -0.45, 0.35, 1, 1, 'g', true, 0, 0, 0);
      tilt("head", -3.3, -8.2, 4.2, 6.6, 3.8, 0.6, 'p', false, 0, 0, 0);
      tilt("head", -2.7, -4.1, 4.25, 5.4, 2.9, 0.5, 'd', false, 0, 0, 0);
      tilt("head", 2.9, -4.1, 4.2, 1.3, 3, 0.6, 's', true, 0, 0, 0);
      tilt("body", -3, -0.5, -2.95, 6, 0.9, 0.8, 'd', false, 0, 0, 0);
      tilt("body", 1.75, 0.1, -3.45, 2.7, 3.5, 0.9, 'p', true, -6, -7, 3);
      tilt("body", 0.9, -0.1, -3.5, 3, 0.45, 0.8, 's', true, 0, -5, 6);
      tilt("body", 2.1, 3.75, -3.3, 2.1, 1.5, 0.8, 's', true, 7, -6, -10);
      tilt("body", -1.7, 5.7, -3.25, 3.4, 0.5, 0.7, 's', false, 0, 0, 0);
      tilt("body", 0.35, 6.4, -3.1, 2.1, 0.95, 0.6, 'p', true, 0, -4, -3);
      tilt("body", 0.35, 7.6, -3.1, 1.95, 0.95, 0.6, 'd', true, 0, -4, -3);
      tilt("body", 0.35, 8.8, -3.1, 1.8, 0.95, 0.6, 'p', true, 0, -4, -3);
      tilt("body", 3.9, 1, -1.7, 0.6, 3.2, 3.4, 'p', true, 0, 0, -2);
      tilt("body", 3.8, 4.5, -1.6, 0.55, 4.4, 3.2, 'd', true, 0, 0, 0);
      tilt("body", 3.95, 5.2, -1, 0.55, 2.6, 2, 's', true, 0, 0, 3);
      tilt("body", -4.25, 10.2, -2.85, 8.5, 0.9, 5.7, 'd', false, 0, 0, 0);
      tilt("body", -1.1, 10, -3.2, 2.2, 1.5, 0.7, 's', false, 0, 0, 0);
      tilt("body", 2, 10.3, -3.1, 2, 1.5, 0.6, 'p', true, 0, -6, 8);
      tilt("body", 3.9, 10, -1.6, 0.7, 2.6, 3.2, 'p', true, 0, 0, -6);
      tilt("body", 0.55, 0.3, 2.35, 3.5, 4.4, 0.8, 'p', true, 0, 5, -4);
      tilt("body", -0.55, -0.2, 2.45, 1.1, 9.6, 1, 's', false, 0, 0, 0);
      tilt("body", 0.8, 5.2, 2.3, 2.8, 1.9, 0.7, 'p', true, 0, 0, 0);
      tilt("body", 0.8, 7.4, 2.3, 2.5, 1.8, 0.6, 'd', true, 0, 0, 0);
      tilt("body", 1.5, 1.2, 3.05, 1.5, 2.4, 0.5, 'd', true, 0, 0, 0);
      tilt("body", 1.95, 1.6, 3.3, 0.6, 1.6, 0.35, 'g', true, 0, 0, 0);
      tilt("arms", -3.3, -2.5, -2.55, 4.5, 0.7, 5.1, 'p', true, 0, 0, 0);
      tilt("arms", -2.6, -2.8, -1.4, 3, 0.45, 2.8, 's', true, 0, 0, 0);
      tilt("arms", -3.35, -1.9, -2.55, 0.9, 2.8, 5.1, 'p', true, 0, 0, 0);
      tilt("arms", -2.6, -1.9, -2.85, 3.6, 2.5, 0.6, 'p', true, 0, 0, 0);
      tilt("arms", -2.6, -1.9, 2.25, 3.6, 2.5, 0.6, 'p', true, 0, 0, 0);
      tilt("arms", -3.2, 0.95, -2.5, 0.8, 0.45, 5, 's', true, 0, 0, 0);
      tilt("arms", -2.95, 2, -1.9, 0.6, 2.2, 3.8, 'd', true, 0, 0, 0);
      tilt("arms", -1.6, 1.9, -2.85, 2.7, 2.3, 0.6, 'd', true, 0, 0, 0);
      tilt("arms", -1.6, 1.9, 2.25, 2.7, 2.3, 0.6, 'd', true, 0, 0, 0);
      tilt("arms", -3.1, 4.7, -1.2, 0.6, 1.3, 2.4, 'd', true, 0, 0, 0);
      tilt("arms", -3.15, 6.3, -2.3, 0.75, 4.3, 4.6, 'p', true, 0, 0, -2);
      tilt("arms", -2, 6.1, -2.95, 3.5, 4.3, 0.65, 'p', true, -2, 0, 0);
      tilt("arms", -2, 6.3, 2.3, 3.5, 4, 0.6, 'p', true, 0, 0, 0);
      tilt("arms", -3.45, 7, -0.5, 0.4, 2.8, 1, 's', true, 0, 0, -2);
      tilt("arms", 1.3, 6.5, -1.9, 0.5, 3.8, 3.8, 'd', true, 0, 0, 0);
      tilt("arms", -2.7, 10.45, -2.65, 4.4, 0.5, 5.3, 's', true, 0, 0, 0);
      tilt("arms", -2.75, 11.1, -1.9, 0.5, 1.5, 3.8, 'p', true, 0, 0, 0);
      tilt("arms", -0.9, 12.05, -0.9, 1.8, 0.4, 1.8, 'g', true, 0, 0, 0);
      tilt("legs", -2.1, 0.7, -2.85, 3.7, 3.3, 0.6, 'p', true, -3, 0, 0);
      tilt("legs", -0.45, 1, -3.1, 0.6, 2.9, 0.5, 's', true, -3, 0, 0);
      tilt("legs", -2.85, 0.8, -1.9, 0.6, 3.5, 3.8, 'd', true, 0, 0, 2);
      tilt("legs", -1.8, 1, 2.2, 3.3, 3.1, 0.6, 'p', true, 0, 0, 0);
      tilt("legs", -1.6, 4.55, -3.05, 3, 1.6, 0.8, 's', true, -5, 0, 0);
      tilt("legs", -0.7, 4.9, -3.3, 1.2, 0.9, 0.5, 'p', true, -5, 0, 0);
      tilt("legs", -2.75, 4.8, -1.1, 0.45, 1.2, 2.2, 'd', true, 0, 0, 0);
      tilt("legs", -1.9, 6.6, -3, 3.5, 3.9, 0.75, 'p', true, 3, 0, 0);
      tilt("legs", -0.4, 6.7, -3.2, 0.6, 3.5, 0.5, 's', true, 3, 0, 0);
      tilt("legs", -2.85, 6.6, -1.8, 0.6, 3.9, 3.6, 'p', true, 0, 0, 0);
      tilt("legs", -3, 7.6, -0.5, 0.4, 2.2, 1, 's', true, 0, 0, 0);
      tilt("legs", -1.6, 6.5, 2.2, 2.9, 3.4, 0.8, 'p', true, -4, 0, 0);
      tilt("legs", -2.35, 10.7, -2.95, 4.2, 0.45, 5.6, 's', true, 0, 0, 0);
      tilt("legs", -1.9, 11, -3.6, 3.5, 1.1, 1.5, 'p', true, 7, 0, 0);
      tilt("legs", -1, 10.9, 2.35, 1.8, 1.2, 0.6, 's', true, 0, 0, 0);
      tilt("legs", -1, 12.1, -1.1, 1.9, 0.4, 2.2, 'g', true, 0, 0, 0);
   }

   public static void dress(SuitModel m, Suit suit, EquipmentSlot slot, String art) {
      if (art.isEmpty()) {
         Detail.dress(m, suit.id, slot, null, -1);
      }
      ScratchModel.dress(m, slot, art.equals("aurelian") ? AURELIAN : art.equals("apogee") ? APOGEE : suit == Suit.TEMPEST ? TEMPEST : suit == Suit.UMBRA ? UMBRA : NOVA, null);
   }

   /** What sits on the chest while the suit is folded away: one of the four studs that hold the core. */
   public static net.minecraft.client.model.geom.ModelPart leaf() {
      var p = new net.minecraft.client.model.geom.ModelPart(new ArrayList<>(), new java.util.HashMap<>());
      ScratchModel.leaf(p, new Shape.Plate("body", 1, 0.75F, -0.5F, 1.5F, 1.5F, 1, 's', 0, 0, 0, false));
      return p;
   }
}
