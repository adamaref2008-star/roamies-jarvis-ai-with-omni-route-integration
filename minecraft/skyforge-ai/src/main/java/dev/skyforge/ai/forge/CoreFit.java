package dev.skyforge.ai.forge;

import dev.skyforge.power.CoreItem;
import dev.skyforge.power.PowerSystem;
import dev.skyforge.registry.ModContent;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.item.ItemStack;

/** Seating and pulling cores when a designed one is involved, so it always comes back as itself. */
public final class CoreFit {
   private CoreFit() {
   }

   public static boolean ours(ServerPlayer p, ItemStack held) {
      return held.has(Forge.CORE_ID.get()) || SuitHelper.socket(p).has(Forge.CORE_ID.get());
   }

   public static boolean install(ServerPlayer p, ItemStack held) {
      if (!(held.getItem() instanceof CoreItem core)) {
         return false;
      }
      Suit suit = SuitHelper.active(p);
      ItemStack socket = SuitHelper.socket(p);
      if (suit == null || socket.isEmpty()) {
         PowerSystem.message(p, "Put on a suit first");
         return false;
      }
      if (core.tier < suit.coreTier()) {
         PowerSystem.message(p, suit.displayName + " needs a " + CoreItem.ofTier(suit.coreTier()).getHoverName().getString() + " or better");
         return false;
      }
      String id = held.get(Forge.CORE_ID.get());
      if (SuitHelper.core(socket) == core.tier && java.util.Objects.equals(id, socket.get(Forge.CORE_ID.get()))) {
         PowerSystem.message(p, "That core is already in place");
         return false;
      }
      String name = held.getHoverName().getString();
      ItemStack old = seated(socket);
      held.consume(1, p);
      socket.set(ModContent.CORE.get(), core.tier);
      if (id == null) {
         socket.remove(Forge.CORE_ID.get());
      } else {
         socket.set(Forge.CORE_ID.get(), id);
      }
      Forge.give(p, old);
      PowerSystem.sound(p, ModContent.CORE_INSERT.get(), 1, 0.9F + core.tier * 0.1F);
      PowerSystem.message(p, name + " seated - " + suit.displayName + " powering up");
      return true;
   }

   /** Take the designed core out, if that is what is in there. */
   public static boolean eject(ServerPlayer p) {
      ItemStack socket = SuitHelper.socket(p);
      if (!socket.has(Forge.CORE_ID.get()) || SuitHelper.core(socket) == 0) {
         return false;
      }
      ItemStack old = seated(socket);
      socket.remove(ModContent.CORE.get());
      socket.remove(Forge.CORE_ID.get());
      Forge.give(p, old);
      PowerSystem.sound(p, ModContent.CORE_EJECT.get(), 1, 1);
      PowerSystem.message(p, "Core removed");
      return true;
   }

   private static ItemStack seated(ItemStack socket) {
      int tier = SuitHelper.core(socket);
      String id = socket.get(Forge.CORE_ID.get());
      if (tier == 0 || id == null) {
         return CoreItem.ofTier(tier);
      }
      ItemStack s = new ItemStack(Forge.CORE_ITEMS.get(Math.min(tier, 4) - 1).get());
      s.set(Forge.CORE_ID.get(), id);
      return s;
   }
}
