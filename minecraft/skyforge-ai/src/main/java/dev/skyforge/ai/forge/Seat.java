package dev.skyforge.ai.forge;

import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import dev.skyforge.ai.heart.Made;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.Weapon;
import java.util.Locale;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.entity.BlockEntity;

/** The last step of printing a suit: which core goes in it, and what its two fires are. */
final class Seat {
   private Seat() {
   }

   private static boolean carries(ServerPlayer p, String id) {
      return p.getAbilities().instabuild || find(p, id) != null;
   }

   private static ItemStack find(ServerPlayer p, String id) {
      for (int i = 0; i < p.getInventory().getContainerSize(); i++) {
         ItemStack s = p.getInventory().getItem(i);
         if (s.getItem() instanceof dev.skyforge.power.CoreItem && id.equals(s.get(Forge.CORE_ID.get()))) {
            return s;
         }
      }
      return null;
   }

   /** Every core strong enough for it, the plain one first. Skyforge's own special ones have to be carried. */
   static void offer(ServerPlayer p, PrinterBlock.Machine m) {
      Suit suit = m.suit();
      Blueprint b = Forge.of(suit);
      JsonObject o = new JsonObject();
      o.addProperty("t", "cores");
      o.addProperty("suit", suit.displayName);
      o.addProperty("at", m.getBlockPos().asLong());
      o.addProperty("glow", b.glow);
      o.addProperty("first_colour", b.fireOne);
      o.addProperty("second_colour", b.fireTwo);
      o.addProperty("flight_colour", b.flame);
      o.addProperty("tier", b.core);
      o.addProperty("first", suit.weapons.get(0).name());
      o.addProperty("second", suit.weapons.size() > 1 ? suit.weapons.get(1).name() : "NONE");
      JsonArray list = new JsonArray();
      Forge.cores().forEach((id, c) -> {
         if (c.tier >= b.core && (!id.equals(Forge.NANO) || suit.nano())) {
            JsonObject k = new JsonObject();
            k.addProperty("id", id);
            boolean special = id.equals(Forge.NANO) || Forge.ready0().containsKey(id);
            k.addProperty("special", special);
            k.addProperty("have", !special || carries(p, id));
            list.add(k);
         }
      });
      o.add("list", list);
      Forge.send(p, o);
   }

   static String pick(ServerPlayer p, JsonObject o) {
      PrinterBlock.Machine m = null;
      if (o.has("at")) {
         m = p.level().isLoaded(BlockPos.of(o.get("at").getAsLong())) && p.level().getBlockEntity(BlockPos.of(o.get("at").getAsLong())) instanceof PrinterBlock.Machine k ? k : null;
      } else {
         for (int cx = p.getBlockX() - 24 >> 4; cx <= p.getBlockX() + 24 >> 4; cx++) {
            for (int cz = p.getBlockZ() - 24 >> 4; cz <= p.getBlockZ() + 24 >> 4; cz++) {
               for (BlockEntity e : p.serverLevel().getChunk(cx, cz).getBlockEntities().values()) {
                  m = e instanceof PrinterBlock.Machine k && k.suit() != null && !k.cored && k.age >= PrinterBlock.TIME ? k : m;
               }
            }
         }
      }
      if (m == null || m.suit() == null || m.cored || m.age < PrinterBlock.TIME || m.getBlockPos().distSqr(p.blockPosition()) > 32 * 32) {
         return "No printed suit is waiting for a core here.";
      }
      Blueprint b = Forge.of(m.suit());
      String id = text(o, "core"), name = "its own core";
      int tier = b.core;
      if (!id.isEmpty() && !id.equals("own")) {
         if (!Forge.cores().containsKey(id)) {                  // said by name
            String said = id.toLowerCase(Locale.ROOT);
            id = Forge.cores().entrySet().stream().filter(e -> e.getValue().name.toLowerCase(Locale.ROOT).contains(said)).map(java.util.Map.Entry::getKey).findFirst().orElse("");
         }
         CoreSpec c = Forge.cores().get(id);
         if (c == null) {
            return "There is no core like that.";
         }
         if (c.tier < b.core) {
            return c.name + " is too weak for " + b.name + ". It needs tier " + b.core + ".";
         }
         if (id.equals(Forge.NANO) && !m.suit().nano()) {
            return "The Nano Core only fits nano suits.";
         }
         if ((id.equals(Forge.NANO) || Forge.ready0().containsKey(id)) && !p.getAbilities().instabuild) {
            ItemStack held = find(p, id);
            if (held == null) {
               return c.name + " has to be in your inventory first.";
            }
            held.shrink(1);
         }
         tier = c.tier;
         name = "the " + c.name;
      } else {
         id = "";
      }
      String first = weapon(text(o, "first")), second = weapon(text(o, "second"));
      if (!first.isEmpty() || o.has("first_colour") || o.has("second_colour") || o.has("flight_colour")) {
         o.addProperty("name", b.name);
         Forge.refire(p, o);
      }
      m.seat(tier, id);
      Made.add(p);
      int n = Made.count(p);
      return b.name + " gets " + name + ". Step into the machine to put it on." + (n < Made.PARTY ? " Suit " + n + " of " + Made.PARTY + "." : "");
   }

   static String weapon(String s) {
      for (Weapon w : Weapon.values()) {
         if (w.name().equalsIgnoreCase(s)) {
            return w.name().toLowerCase(Locale.ROOT);
         }
      }
      return "";
   }

   private static String text(JsonObject o, String key) {
      return o.has(key) ? o.get(key).getAsString().strip() : "";
   }
}
